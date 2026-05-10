import os
import json
import base64
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any, Literal
from .models import SessionLedger, CSGScript, StrategicPlan
from .planner import PlannerCompiler
from .engine import resolve_scene
from .renderer import render_scene
from .utils import VLMClient

class LedgerManager:
    def __init__(self, output_root: str = "output"):
        self.output_root = Path(output_root)
        self.session_dir, self.ledger_path, self.ledger = None, None, None

    def initialize_session(self, prompt: str):
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_prompt = "".join(x for x in prompt[:30] if x.isalnum() or x in " -_").strip()
        self.session_dir = self.output_root / f"{ts}_{safe_prompt}"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        (self.session_dir / "cycles").mkdir(exist_ok=True)
        self.ledger_path = self.session_dir / "session_log.json"
        self.ledger = SessionLedger(root_prompt=prompt)
        self._persist()

    def _persist(self):
        if self.ledger and self.ledger_path:
            tmp = self.ledger_path.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f: f.write(self.ledger.model_dump_json(indent=2))
            if self.ledger_path.exists(): os.remove(self.ledger_path)
            os.replace(tmp, self.ledger_path)

    def log_event(self, role: str, content: Any):
        self.ledger.history.append({"role": role, "content": content})
        self._persist()

    def log_output(self, cycle: int, svg: str, png: str):
        self.ledger.output_files.append({"cycle": cycle, "svg": str(svg), "png": str(png)})
        self._persist()

class Pipeline:
    def __init__(self, output_root: str = "output"):
        self.lm = LedgerManager(output_root)
        self.planner = PlannerCompiler()
        self.vlm = VLMClient()

    async def run(self, prompt: str, max_cycles: int = 100):
        self.lm.initialize_session(prompt)
        print(f"Session: {self.lm.session_dir}")
        
        history: List[Dict[str, Any]] = []
        current_script_json = "None (Initial Attempt)"
        last_png = None

        for i in range(max_cycles):
            print(f"\n--- Cycle {i} ---")
            
            # 1. Strategist Pass
            print("Strategist: Thinking...")
            plan: StrategicPlan = await self.planner.think(prompt, history, image_path=last_png)
            
            print(f"Analysis: {plan.analysis}")
            print(f"Signal: {plan.status}")

            if plan.status == "FINISH":
                print("FINISH signal received. Design complete.")
                self.lm.ledger.status = "completed"
                self.lm._persist()
                return

            if plan.status == "RESTART":
                print("RESTART signal received. Discarding script and pivoting.")
                current_script_json = "None (Hard Restart)"
                history.append({"role": "user", "content": "SYSTEM: Hard restart triggered. Previous script discarded. Pivot to a completely new direction."})
                self.lm.log_event("user", history[-1]["content"])
                last_png = None # Clear visual context for the fresh start
                continue

            # 2. Coder Pass
            print("Coder: Updating script...")
            script = await self.planner.code(plan, current_script_json)
            current_script_json = script.model_dump_json(indent=2)

            # 3. Engine Pass
            try:
                res, _ = resolve_scene(script.get_real_shapes())
                svg_p = self.lm.session_dir / "cycles" / f"cycle_{i}.svg"
                png_p = self.lm.session_dir / "cycles" / f"cycle_{i}.png"
                render_scene(res, str(svg_p), str(png_p))
                print(f"Rendered: {svg_p}")
                last_png = str(png_p)
                self.lm.log_output(i, str(svg_p), str(png_p))
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"Engine Error: {e}")
                history.append({"role": "user", "content": f"ENGINE ERROR: {e}. Fix geometry."})
                continue

            # 4. Art Director Pass
            print("Art Director: Inspecting...")
            vlm_json = self.vlm.get_critique(prompt, str(last_png))
            
            # 5. History Update
            history.append({"role": "assistant", "content": plan.model_dump_json()})
            history.append({"role": "user", "content": f"VISUAL FEEDBACK FOR CYCLE {i}:\n{vlm_json}"})
            
            self.lm.log_event("assistant", history[-2]["content"])
            self.lm.log_event("user", history[-1]["content"])

        self.lm.ledger.status = "completed"
        self.lm._persist()
