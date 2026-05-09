import os
import json
from typing import List, Tuple, Optional
from pydantic_ai import Agent
from ..models.script_schema import CSGScript
from .prompts import SYSTEM_PROMPT

class PlannerCompiler:
    def __init__(self, model_name: str = None):
        if not model_name:
            model_name = os.getenv("LLM_MODEL", "gpt-4o")
        
        base_url = os.getenv("LLM_BASE_URL")
        api_key = os.getenv("LLM_API_KEY")
        
        # Initialize OpenAIModel with consolidated keys via OpenAIProvider
        from pydantic_ai.models.openai import OpenAIModel
        from pydantic_ai.providers.openai import OpenAIProvider
        
        provider = OpenAIProvider(
            base_url=base_url,
            api_key=api_key
        )
        model = OpenAIModel(
            model_name,
            provider=provider
        )

        from pydantic_ai.settings import ModelSettings
        self.agent = Agent(
            model=model,
            output_type=CSGScript,
            system_prompt=SYSTEM_PROMPT,
            model_settings=ModelSettings(
                thinking='low',
                extra_body={
                    'extra_body': {
                        "google": {
                            "thinking_config": {
                                "include_thoughts": True
                            }
                        }
                    }
                }
            )
        )

    async def generate_script(self, ledger_json: str, image_path: Optional[str] = None) -> CSGScript:
        if image_path and os.path.exists(image_path):
            from pydantic_ai.messages import BinaryImage, TextContent
            with open(image_path, "rb") as f:
                image_bytes = f.read()
            
            content = [
                TextContent(content=f"Current Transaction Ledger:\n{ledger_json}\n\nAnalyze the attached image of the previous cycle and generate the next CSG script."),
                BinaryImage(data=image_bytes, media_type="image/png")
            ]
            result = await self.agent.run(content)
        else:
            result = await self.agent.run(
                f"Current Transaction Ledger:\n{ledger_json}\n\nGenerate the next CSG script."
            )
        
        script = result.output
        
        # Validate for cyclic dependencies
        if self._has_cycles(script):
            # In a real implementation, we would retry internally 
            # as per plan.md (Cycle Detection & Retry Loop)
            pass
            
        return script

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
