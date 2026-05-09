import os
import json
import base64
import asyncio
import httpx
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
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.RequestError, Exception)),
        reraise=True
    )
    async def _call_llm(self, messages: list, tools: list) -> dict:
        """Internal helper to call the LLM with raw response handling and retries."""
        try:
            # We use a direct httpx call to have full control over parsing and avoid 
            # library-level Pydantic validation which often fails on Gemini's finish_reason.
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
                        "tool_choice": "auto"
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

        # Use 'auto' to allow the model to provide the Thinking/Planning text in 'content'
        tool_choice = "auto"

        last_error = ""
        for attempt in range(3):
            try:
                if last_error:
                    messages.append({"role": "user", "content": f"CRITICAL FAILURE: {last_error}. You MUST use the 'submit_csg_script' tool. Ensure the 'shapes' list is NOT empty."})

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
                            "tool_choice": tool_choice
                        },
                        timeout=120.0
                    )
                    resp.raise_for_status()
                    response_json = resp.json()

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
                    arguments = json.loads(arguments_str)
                    script = CSGScript.model_validate(arguments)
                # 2. Resilient Fallback (If it returned RAW JSON instead of a tool call)
                else:
                    if not thinking_text:
                        raise ValueError("No tool_calls or content found in response.")
                    
                    # Robust JSON extraction
                    json_str = ""
                    if "```json" in thinking_text:
                        json_str = thinking_text.split("```json")[1].split("```")[0].strip()
                    elif "{" in thinking_text and "}" in thinking_text:
                        start = thinking_text.find("{")
                        end = thinking_text.rfind("}") + 1
                        json_str = thinking_text[start:end]
                    
                    if not json_str:
                        raise ValueError("Model returned conversational text instead of a tool call.")
                        
                    script = CSGScript.model_validate_json(json_str)
                    # Clean up thinking text if it contains the JSON block
                    thinking_text = thinking_text.split("```json")[0].strip() if "```json" in thinking_text else thinking_text.split("{")[0].strip()
                
                if not script.shapes:
                    raise ValueError("LLM generated an empty script (no shapes).")
                
                return script, thinking_text

            except Exception as e:
                last_error = str(e)
                print(f"Planner Attempt {attempt} failed: {last_error}")
                if attempt == 2:
                    raise e
        
        raise ValueError("Failed to generate script after multiple attempts.")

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
