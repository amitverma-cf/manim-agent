import os
import json
import base64
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any, Literal
from .models import SessionLedger, CSGScript, StrategicPlan, ResolvedMetadata, ToolShape
from .planner import PlannerCompiler
from .engine import resolve_scene, ResolvedShape
from .renderer import render_scene, render_debug_scene
from .utils import VLMClient, set_llm_log_callback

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
            os.replace(tmp, self.ledger_path)

    def log_event(self, role: str, content: Any):
        if not self.ledger: return
        self.ledger.history.append({"role": role, "content": content})
        self._persist()

    def log_output(self, cycle: int, svg: str, png: str):
        if not self.ledger: return
        self.ledger.output_files.append({"cycle": cycle, "svg": str(svg), "png": str(png)})
        self._persist()

    def log_llm(self, data: dict):
        if not self.ledger: return
        self.ledger.llm_transactions.append(data)
        self._persist()

class Pipeline:
    def __init__(self, output_root: str = "output"):
        self.lm = LedgerManager(output_root)
        self.planner = PlannerCompiler()
        self.vlm = VLMClient()
        set_llm_log_callback(self.lm.log_llm)

    async def run(self, prompt: str, max_cycles: int = 100):
        self.lm.initialize_session(prompt)
        print(f"Session: {self.lm.session_dir}")
        
        compressed_history: List[Dict[str, Any]] = []
        current_tool_shapes: Dict[str, ToolShape] = {}
        current_script_json = "[]"
        last_png = None
        consecutive_failure_count = 0

        for i in range(max_cycles):
            print(f"\n--- Cycle {i} ---")
            
            # 1. Strategist Pass
            print("Strategist: Thinking...")
            try:
                plan: StrategicPlan = await self.planner.think(prompt, compressed_history, image_path=last_png)
            except Exception as e:
                print(f"Strategist Error: {e}")
                break
                
            print(f"Analysis: {plan.analysis}")
            print(f"Signal: {plan.status}")

            if plan.status == "FINISH":
                if i == 0:
                    print("FINISH signal received on cycle 0. Ignoring to force at least one generation.")
                else:
                    print("FINISH signal received. Design complete.")
                    if self.lm.ledger:
                        self.lm.ledger.status = "completed"
                    self.lm._persist()
                    return

            if plan.status == "RESTART":
                print("RESTART signal received. Discarding script and pivoting.")
                current_tool_shapes = {}
                current_script_json = "[]"
                msg = "SYSTEM: Hard restart triggered. Previous script discarded. Pivot to a new direction."
                compressed_history.append({"role": "user", "content": msg})
                self.lm.log_event("user", msg)
                last_png = None
                continue

            # 2. Coder Pass
            print("Coder: Updating script...")
            try:
                delta = await self.planner.code(plan, current_script_json)
                
                # Apply delta actions to a temporary copy
                new_tool_shapes = current_tool_shapes.copy()
                for action in delta.actions:
                    if action.action == "add" and action.add_shape:
                        new_tool_shapes[action.id] = action.add_shape
                    elif action.action == "delete":
                        if action.id in new_tool_shapes:
                            del new_tool_shapes[action.id]
                    elif action.action == "modify" and action.modify_updates:
                        if action.id in new_tool_shapes:
                            old_shape = new_tool_shapes[action.id].model_dump()
                            updates = action.modify_updates.model_dump(exclude_unset=True)
                            old_shape.update(updates)
                            new_tool_shapes[action.id] = ToolShape(**old_shape)

                # 3. Engine Pass (using the proposed new state)
                new_shapes = [s.to_real_shape() for s in new_tool_shapes.values()]
                res, _ = resolve_scene(new_shapes)
                
                # If Engine succeeds, commit the new state
                current_tool_shapes = new_tool_shapes
                current_script_json = json.dumps([s.model_dump() for s in current_tool_shapes.values()], indent=2)
                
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
                
                state_summary = " | ".join([m.to_summary() for m in metadata_list])
                
                if not self.lm.session_dir: continue
                svg_p = self.lm.session_dir / "cycles" / f"cycle_{i}.svg"
                png_p = self.lm.session_dir / "cycles" / f"cycle_{i}.png"
                debug_png_p = self.lm.session_dir / "cycles" / f"cycle_{i}_debug.png"
                
                render_scene(res, str(svg_p), str(png_p))
                render_debug_scene(res, str(debug_png_p))
                
                print(f"Rendered: {svg_p}")
                last_png = str(debug_png_p)
                self.lm.log_output(i, str(svg_p), str(png_p))
                
                consecutive_failure_count = 0
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"Engine/Coder Error: {e}")
                consecutive_failure_count += 1
                compressed_history.append({"role": "user", "content": f"ERROR: {e}. Fix your logic."})
                if consecutive_failure_count >= 3:
                    print("3 Consecutive failures! Forcing restart.")
                    msg = "SYSTEM: 3 consecutive failures. Hard restart triggered."
                    compressed_history.append({"role": "user", "content": msg})
                    self.lm.log_event("user", msg)
                    current_tool_shapes = {}
                    current_script_json = "[]"
                    consecutive_failure_count = 0
                continue

            # 4. Art Director Pass
            print("Art Director: Inspecting...")
            vlm_json = self.vlm.get_critique(prompt, str(last_png), metadata=state_summary)
            
            # 5. History Update (Compressed JSON)
            # Scrub previous images from history to prevent context bloat
            for h in compressed_history:
                if h["role"] == "user" and isinstance(h["content"], list):
                    for item in h["content"]:
                        if item.get("type") == "image_url":
                            item["image_url"]["url"] = "data:image/png;base64,[Image Evaluated in Previous Cycle]"

            assist_content = plan.model_dump_json()
            user_content = f"VISUAL FEEDBACK FOR CYCLE {i}:\n{vlm_json}\n\nEXACT RESOLVED STATE:\n{state_summary}"
            
            compressed_history.append({"role": "assistant", "content": assist_content})
            compressed_history.append({"role": "user", "content": user_content})
            
            self.lm.log_event("assistant", assist_content)
            self.lm.log_event("user", user_content)
            
            # Sync to ledger
            if self.lm.ledger:
                self.lm.ledger.compressed_history = [json.dumps(h) for h in compressed_history]
            self.lm._persist()

        if self.lm.ledger:
            self.lm.ledger.status = "completed"
        self.lm._persist()
