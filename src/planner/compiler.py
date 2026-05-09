import os
import json
import base64
import asyncio
import httpx
import ast
from typing import List, Tuple, Optional
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from ..models.script_schema import CSGScript
from .prompts import SYSTEM_PROMPT

class PlannerCompiler:
    def __init__(self, model_name: str = None):
        self.model = model_name or os.getenv("LLM_MODEL", "gpt-4o")
        self.client = OpenAI(
            api_key=os.getenv("LLM_API_KEY"),
            base_url=os.getenv("LLM_BASE_URL")
        )
        
        # Extract JSON schema for the tool
        self.script_schema = CSGScript.model_json_schema()

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=20),
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.RequestError)),
        reraise=True
    )
    async def _call_llm(self, messages: list, tools: list) -> dict:
        """Internal helper to call the LLM with raw response handling and retries."""
        try:
            async with httpx.AsyncClient() as http_client:
                resp = await http_client.post(
                    f"{self.client.base_url}chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.client.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "tools": tools,
                        "tool_choice": {"type": "function", "function": {"name": "submit_csg_script"}}
                    },
                    timeout=120.0
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 503:
                print("Gemini API: 503 Service Unavailable. Retrying...")
            raise e
        except Exception as e:
            print(f"LLM Call Error: {e}")
            raise e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=5, max=60),
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.RequestError, ValueError)),
        reraise=True
    )
    async def generate_script(self, ledger_json: str, image_path: Optional[str] = None) -> Tuple[CSGScript, str]:
        # Extract the current script from the ledger to enable progressive design
        ledger_data = json.loads(ledger_json)
        current_script_json = "None (Starting New Design)"
        if ledger_data.get("cycles"):
            # Find the most recent successful script in history
            for cycle in reversed(ledger_data["cycles"]):
                for entry in reversed(cycle.get("entries", [])):
                    if entry["type"] == "script":
                        current_script_json = json.dumps(entry["data"], indent=2)
                        break
                if current_script_json != "None (Starting New Design)": break

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
        ]
        
        user_text = (
            f"GOAL: {ledger_data['root_prompt']}\n\n"
            f"CURRENT BASELINE SCRIPT:\n{current_script_json}\n\n"
            f"TRANSACTION LEDGER (HISTORY & FEEDBACK):\n{ledger_json}\n\n"
            f"INSTRUCTION: Apply the ReAct framework (THOUGHT -> DECISION -> PLAN) then call `submit_csg_script`."
        )
        user_content = [{"type": "text", "text": user_text}]
        
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                image_bytes = f.read()
            base64_image = base64.b64encode(image_bytes).decode('utf-8')
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{base64_image}"}
            })
            
        messages.append({"role": "user", "content": user_content})

        tools = [
            {
                "type": "function",
                "function": {
                    "name": "submit_csg_script",
                    "description": "Submit the updated CSG script for the next iteration cycle.",
                    "parameters": self.script_schema
                }
            }
        ]

        try:
            response_json = await self._call_llm(messages, tools)

            if 'choices' not in response_json or not response_json['choices']:
                raise ValueError("Empty or malformed response.")

            choice = response_json['choices'][0]
            message = choice.get('message', {})
            thinking_text = message.get('content', '')
            
            # 1. Try Tool Calls (Preferred)
            if 'tool_calls' in message and message['tool_calls']:
                tool_call = message['tool_calls'][0]
                arguments_str = tool_call['function']['arguments']
                print(f"DEBUG: Tool Call Arguments: {arguments_str[:200]}...")
                arguments = _loads_relaxed(arguments_str)
                script = CSGScript.model_validate(_coerce_script_object(arguments))
            # 2. Resilient Fallback (If it returned RAW JSON instead of a tool call)
            else:
                if not thinking_text:
                    raise ValueError("No tool_calls or content found in response.")
                
                candidates = _extract_json_candidates(thinking_text)
                parsed = None
                for json_str in candidates:
                    try:
                        parsed = _loads_relaxed(json_str)
                        parsed = _coerce_script_object(parsed)
                        CSGScript.model_validate(parsed)
                        break
                    except Exception:
                        parsed = None

                if parsed is None:
                    # If we have thinking text but no JSON, it's a conversational failure
                    # We raise ValueError to trigger the retry with a specific prompt
                    messages.append({"role": "assistant", "content": thinking_text})
                    messages.append({"role": "user", "content": "You provided invalid or missing tool JSON. Call submit_csg_script now with exactly one object containing cycle_summary and shapes. Do not include markdown, Python dict syntax, comments, or prose."})
                    raise ValueError("Model returned conversational text instead of a tool call.")
                    
                script = CSGScript.model_validate(parsed)
                # Clean up thinking text if it contains the JSON block
                thinking_text = thinking_text.split("```json")[0].strip() if "```json" in thinking_text else thinking_text.split("{")[0].strip()
            
            if not script.shapes:
                raise ValueError("LLM generated an empty script (no shapes).")
            
            return script, thinking_text

        except Exception as e:
            print(f"Planner Error: {e}")
            raise e

    def _has_cycles(self, script: CSGScript) -> bool:
        # Kahn's algorithm or DFS for cycle detection in anchors
        adj = {}
        for s in script.shapes:
            if s.anchor:
                target = s.anchor.target
                if target not in adj: adj[target] = []
                adj[target].append(s.id)
        
        # Standard cycle detection
        visited = set()
        path = set()
        
        def visit(u):
            if u in path: return True
            if u in visited: return False
            visited.add(u)
            path.add(u)
            for v in adj.get(u, []):
                if visit(v): return True
            path.remove(u)
            return False
            
        for s in script.shapes:
            if visit(s.id): return True
        return False


def _loads_relaxed(raw: str):
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    try:
        return ast.literal_eval(text)
    except Exception:
        pass
    candidates = _extract_json_candidates(text)
    last_error = None
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except Exception as e:
            last_error = e
        try:
            return ast.literal_eval(candidate)
        except Exception as e:
            last_error = e
    if last_error:
        raise last_error
    raise ValueError("No JSON object found.")


def _extract_json_candidates(text: str) -> List[str]:
    candidates: List[str] = []
    if "```json" in text:
        for part in text.split("```json")[1:]:
            block = part.split("```", 1)[0].strip()
            if block:
                candidates.append(block)
    if "```" in text:
        for part in text.split("```")[1::2]:
            block = part.strip()
            if block and block not in candidates:
                candidates.append(block)

    stack = []
    start = None
    in_string = False
    escape = False
    for i, ch in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            if not stack:
                start = i
            stack.append(ch)
        elif ch in "}]":
            if stack:
                opener = stack[-1]
                if (opener == "{" and ch == "}") or (opener == "[" and ch == "]"):
                    stack.pop()
                    if not stack and start is not None:
                        candidate = text[start:i + 1].strip()
                        if candidate not in candidates:
                            candidates.append(candidate)
                        start = None
    if "{" in text and "}" in text:
        fallback = text[text.find("{"):text.rfind("}") + 1].strip()
        if fallback and fallback not in candidates:
            candidates.append(fallback)
    return candidates


def _coerce_script_object(obj):
    if isinstance(obj, list):
        return {"cycle_summary": "Recovered shape list from model response.", "shapes": obj}
    if isinstance(obj, dict):
        if "cycle_summary" in obj and "shapes" in obj:
            return obj
        if "id" in obj and "type" in obj:
            return {"cycle_summary": "Recovered single shape from model response.", "shapes": [obj]}
        for value in obj.values():
            if isinstance(value, dict) and "cycle_summary" in value and "shapes" in value:
                return value
    return obj
