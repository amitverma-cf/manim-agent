import os
import base64
import instructor
from typing import List, Dict, Any, Optional, cast
from openai import AsyncOpenAI
from .models import CSGScript, StrategicPlan, StrategicDelta

from .utils import log_llm_transaction

COMMON_STRATEGIES = """
V2 DESIGN STRATEGIES (STRICT NUMERICAL REASONING):
1. SPATIAL PRECISION: Every move MUST be defined by exact coordinates. Use the 10x10 grid labels (XxY) in blue and black shape metadata ID(cx:Xxcy:YxWxH).
2. COORDINATES: Canvas is exactly 1000x1000.
3. POSITIONING MODES:
   - ABSOLUTE (ROOTS): If 'anchor_target' is empty, the coordinates in your 'd' path are absolute world coordinates.
   - RELATIVE (CHILDREN): If 'anchor_target' is set, the engine will align the child's anchor to the parent's anchor. Use 'offset_x/y' for fine-tuning.
4. COLOR & CONTRAST: 
   - MANDATORY BACKGROUND: Your first shape MUST be a white rectangle covering (0x0) to (1000x1000).
   - VIBRANT COLORS: Use hex codes. Avoid default black (#000000) for primary subjects.
5. PURE BEZIER (STRICT COMMANDS):
   - ONLY use: M, L, H, V, Q, C, Z.
   - NOTE: AVOID A, S, or T. If you use them, the engine will attempt to convert them, but native C/Q curves are more reliable.
   - CIRCLES: Use 4 Cubic Bezier (C) segments.
     Example Circle (R=100 at 500,500): "M 500 400 C 555 400, 600 445, 600 500 C 600 555, 555 600, 500 600 C 445 600, 400 555, 400 500 C 400 445, 445 400, 500 400 Z"
"""
THINKER_PROMPT = """
You are the Strategist for a Vector Agent. You must lead the design using STRICT NUMERICAL SPATIAL REASONING.
ROOT PROMPT: "{root_prompt}"

Your analysis MUST reference specific (XxY) blue grid labels and black shape metadata. 
MANDATORY: For every adjustment, identify exactly which blue grid label (e.g., 500x300) the shape is in, and specify the target coordinate for the next step using only the XxY format.

DECISION LOGIC:
- CONTINUE: Use if the design needs refinement. Specify EXACT numerical target coordinates using 'XxY' format.
- FINISH: Use ONLY when perfect numerical alignment is achieved.
- RESTART: Use if geometry is messy. Explain numerically why the pivot is necessary.

IMPORTANT: You MUST respond with a VALID JSON object matching the requested schema. DO NOT include any prose outside the JSON.
The design history is provided as JSON-serialized strings. Maintain this structured pattern.

{common_strategies}
"""

CODER_PROMPT = """
You are the Technical Coder. You translate the Strategist's numerical pixel-targets into a precise Pydantic delta script.
Take the delta PLAN and the CURRENT BASELINE SCRIPT. 
Output the NEW actions to apply (add, modify, delete).

STRICT RULE: All coordinates in 'd' and 'offset_x/y' MUST be mathematically calculated to hit the Strategist's exact pixel targets. 
ONLY use 'bezier_path' type. 'scale_x' and 'scale_y' allow non-uniform scaling.

IMPORTANT: You MUST respond with a VALID JSON object matching the requested schema. DO NOT include any reasoning text or prose outside the JSON.
"""

class PlannerCompiler:
    def __init__(self, model_name: Optional[str] = None):
        base_client = AsyncOpenAI(
            api_key=os.getenv("LLM_API_KEY") or "EMPTY", 
            base_url=os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1"
        )
        self.client = instructor.from_openai(base_client, mode=instructor.Mode.MD_JSON)
        self.model = model_name or os.getenv("LLM_MODEL") or "gpt-4o"

    async def think(self, root_prompt: str, history: List[Dict[str, Any]], image_path: Optional[str] = None) -> StrategicPlan:
        msg_content: List[Dict[str, Any]] = []
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f: img_b64 = base64.b64encode(f.read()).decode('utf-8')
            msg_content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}})
        msg_content.append({"type": "text", "text": f"CURRENT PROGRESS for '{root_prompt}'. Provide next step."})
        
        messages = [
            {"role": "system", "content": THINKER_PROMPT.format(root_prompt=root_prompt, common_strategies=COMMON_STRATEGIES)},
            *history,
            {"role": "user", "content": msg_content}
        ]
        
        try:
            resp = await self.client.chat.completions.create(
                model=self.model,
                response_model=StrategicPlan,
                messages=cast(Any, messages),
                temperature=0.0
            )
            log_llm_transaction({"model": self.model, "messages": messages}, resp.model_dump())
            return resp
        except Exception as e:
            log_llm_transaction({"error": str(e), "messages": messages}, None)
            raise e

    async def code(self, plan: StrategicPlan, current_script_json: str) -> StrategicDelta:
        messages = [
            {"role": "system", "content": CODER_PROMPT},
            {"role": "user", "content": f"BASELINE SCRIPT:\n{current_script_json}\n\nSTRATEGIC PLAN:\n{plan.model_dump_json(indent=2)}"}
        ]
        
        try:
            delta = await self.client.chat.completions.create(
                model=self.model,
                response_model=StrategicDelta,
                messages=cast(Any, messages),
                temperature=0.0
            )
            log_llm_transaction({"model": self.model, "messages": messages}, delta.model_dump())
            return delta
        except Exception as e:
            log_llm_transaction({"error": str(e), "messages": messages}, None)
            raise e
