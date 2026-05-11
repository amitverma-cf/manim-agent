import os
import json
import base64
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any, Literal
from .models import SessionLedger, CSGScript, StrategicPlan, ResolvedMetadata
from .planner import PlannerCompiler
from .engine import resolve_scene, ResolvedShape
from .renderer import render_scene, render_debug_scene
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
        
        compressed_history: List[Dict[str, Any]] = []
        current_script_json = "None (Initial Attempt)"
        last_png = None

        for i in range(max_cycles):
            print(f"\n--- Cycle {i} ---")
            
            # 1. Strategist Pass
            print("Strategist: Thinking...")
            plan: StrategicPlan = await self.planner.think(prompt, compressed_history, image_path=last_png)
            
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
                msg = "SYSTEM: Hard restart triggered. Previous script discarded. Pivot to a new direction."
                compressed_history.append({"role": "user", "content": msg})
                self.lm.log_event("user", msg)
                last_png = None
                continue

            # 2. Coder Pass
            print("Coder: Updating script...")
            script = await self.planner.code(plan, current_script_json)
            current_script_json = script.model_dump_json(indent=2)

            # 3. Engine Pass
            try:
                res, _ = resolve_scene(script.get_real_shapes())
                
                # Collect Numerical Metadata
                metadata_list = []
                for sid, r in res.items():
                    if not r.world_geometry: continue
                    b = r.world_geometry.getBounds()
                    metadata_list.append(ResolvedMetadata(
                        id=sid, cx=b.centerX(), cy=b.centerY(), 
                        w=b.width(), h=b.height(), 
                        fill=r.shape_def.style.fill, visible=r.is_visible
                    ))
                
                state_summary = " | ".join([m.to_summary() for m in metadata_list if m.visible])
                
                svg_p = self.lm.session_dir / "cycles" / f"cycle_{i}.svg"
                png_p = self.lm.session_dir / "cycles" / f"cycle_{i}.png"
                debug_png_p = self.lm.session_dir / "cycles" / f"cycle_{i}_debug.png"
                
                render_scene(res, str(svg_p), str(png_p))
                render_debug_scene(res, str(debug_png_p))
                
                print(f"Rendered: {svg_p}")
                last_png = str(debug_png_p)
                self.lm.log_output(i, str(svg_p), str(png_p))
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"Engine Error: {e}")
                compressed_history.append({"role": "user", "content": f"ENGINE ERROR: {e}. Fix geometry."})
                continue

            # 4. Art Director Pass
            print("Art Director: Inspecting...")
            vlm_json = self.vlm.get_critique(prompt, str(last_png), metadata=state_summary)
            
            # 5. History Update (Compressed JSON)
            # We use a compact JSON string to keep the model in JSON-mode while satisfying the compression request
            assist_content = plan.model_dump_json()
            user_content = f"VISUAL FEEDBACK FOR CYCLE {i}:\n{vlm_json}\n\nEXACT RESOLVED STATE:\n{state_summary}"
            
            compressed_history.append({"role": "assistant", "content": assist_content})
            compressed_history.append({"role": "user", "content": user_content})
            
            self.lm.log_event("assistant", assist_content)
            self.lm.log_event("user", user_content)

        self.lm.ledger.status = "completed"
        self.lm._persist()
