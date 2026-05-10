import os
import base64
import instructor
from typing import List, Dict, Any
from openai import AsyncOpenAI
from .models import CSGScript, StrategicPlan, StrategicDelta

COMMON_STRATEGIES = """
V2 DESIGN STRATEGIES:
1. VISUAL INTELLIGENCE: Use previous renders to analyze spatial relationships.
2. COORDINATES: Canvas is 1000x1000. Roots use absolute (0-1000). Children use local offsets (-50 to 50).
3. COLOR & CONTRAST: 
   - MANDATORY BACKGROUND: Your first shape MUST be a white rectangle (e.g. id: 'bg', fill: '#FFFFFF', d: 'M 0 0 L 1000 0 L 1000 1000 L 0 1000 Z').
   - VIBRANT COLORS: Use hex codes. Do NOT leave shapes as black (#000000) unless intended.
4. RELATIONSHIPS: Always use anchors. New shapes are added ON TOP. 
5. PURE BEZIER: Every shape must be a 'bezier_path' in 'd'.
"""

THINKER_PROMPT = """
You are the Strategist for a Vector Agent. Lead the design based on iterative visual feedback.
ROOT PROMPT: "{root_prompt}"

DECISION LOGIC:
- CONTINUE: Use if the current design is on the right track but needs refinement or additional parts.
- FINISH: Use ONLY when the design perfectly matches the prompt and visual feedback is positive.
- RESTART: Use if the current design is "beyond repair" (e.g., fundamentally wrong proportions, messy geometry, or failed strategy). This will clear the script and allow a fresh start.

{common_strategies}
"""

CODER_PROMPT = """
You are the Technical Coder. Take the delta PLAN and the CURRENT BASELINE SCRIPT. 
Output the NEW CUMULATIVE script. Replace shapes by ID, append new ones. 
STRICT RULE: ONLY use 'bezier_path' type.
"""

class PlannerCompiler:
    def __init__(self, model_name: str = None):
        base_client = AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"), base_url=os.getenv("LLM_BASE_URL"))
        self.client = instructor.from_openai(base_client, mode=instructor.Mode.MD_JSON)
        self.model = model_name or os.getenv("LLM_MODEL", "gpt-4o")

    async def think(self, root_prompt: str, history: List[Dict[str, Any]], image_path: str = None) -> StrategicPlan:
        msg_content = []
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f: img_b64 = base64.b64encode(f.read()).decode('utf-8')
            msg_content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}})
        msg_content.append({"type": "text", "text": f"CURRENT PROGRESS for '{root_prompt}'. Provide next step."})
        
        messages = [
            {"role": "system", "content": THINKER_PROMPT.format(root_prompt=root_prompt, common_strategies=COMMON_STRATEGIES)},
            *history,
            {"role": "user", "content": msg_content}
        ]
        
        return await self.client.chat.completions.create(
            model=self.model,
            response_model=StrategicPlan,
            messages=messages,
            temperature=0.0
        )

    async def code(self, plan: StrategicPlan, current_script_json: str) -> CSGScript:
        messages = [
            {"role": "system", "content": CODER_PROMPT},
            {"role": "user", "content": f"BASELINE SCRIPT:\n{current_script_json}\n\nDELTA PLAN:\n{plan.model_dump_json(indent=2)}"}
        ]
        
        delta = await self.client.chat.completions.create(
            model=self.model,
            response_model=StrategicDelta,
            messages=messages,
            temperature=0.0
        )
        
        real_shapes = [ts.to_real_shape() for ts in delta.shapes]
        return CSGScript(shapes=real_shapes)
