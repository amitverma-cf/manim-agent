import os
import asyncio
from pathlib import Path
from typing import Optional

from .ledger import LedgerManager
from .planner.compiler import PlannerCompiler
from .engine.resolver import resolve_scene
from .engine.renderer import render_scene
from .auditor.structural import audit_scene
from .director.vlm_client import VLMClient
from .director.critic_parser import parse_vlm_critique

class Pipeline:
    def __init__(self, output_root: str = "output"):
        self.ledger_manager = LedgerManager(output_root)
        self.planner = PlannerCompiler()
        self.vlm_client = VLMClient()

    async def run(self, prompt: str, max_cycles: int = 10):
        self.ledger_manager.initialize_ledger(prompt)
        print(f"Session initialized: {self.ledger_manager.session_dir}")

        best_score = float('inf')
        best_cycle_data = None
        last_png_path = None

        for i in range(max_cycles):
            print(f"\n--- Cycle {i} ---")
            cycle = self.ledger_manager.start_new_cycle()
            
            # 1. Planner
            ledger_json = self.ledger_manager.serialize_for_llm()
            try:
                # V2 Improvement: Multimodal planning
                script = await self.planner.generate_script(ledger_json, image_path=last_png_path)
                self.ledger_manager.append_entry("script", script)
                print(f"Planner: {script.cycle_summary}")
            except Exception as e:
                print(f"Planner Error: {e}")
                self.ledger_manager.set_status("failed")
                return

            # 2. Engine
            try:
                resolved_shapes = resolve_scene(script.shapes)
                
                cycle_dir = self.ledger_manager.get_current_cycle_dir()
                svg_path = cycle_dir / f"cycle_{i}.svg"
                png_path = cycle_dir / f"cycle_{i}.png"
                
                render_scene(resolved_shapes, str(svg_path), str(png_path))
                self.ledger_manager.update_cycle_outputs(str(svg_path), str(png_path))
                print(f"Engine: Rendered {svg_path}")
                last_png_path = str(png_path)
            except Exception as e:
                print(f"Engine Crash: {e}")
                self.ledger_manager.append_entry("engine_crash", {
                    "exception": type(e).__name__,
                    "message": str(e)
                })
                continue # Try next cycle with error info

            # 3. Auditor
            violations = audit_scene(resolved_shapes)
            if violations:
                print(f"Auditor: {len(violations)} violations found.")
                for v in violations:
                    self.ledger_manager.append_entry("auditor_violation", v.model_dump())
                
                # Scoring for Best-of (V2)
                score = len(violations) * 100
                if score < best_score:
                    best_score = score
                    best_cycle_data = (svg_path, png_path, i)
                continue # Skip VLM, fix geometry first

            # 4. VLM Art Director
            vlm_text = self.vlm_client.get_critique(prompt, str(png_path))
            approved, critiques = parse_vlm_critique(vlm_text)
            
            # Scoring for Best-of (V2)
            # Complexity = sum of vertices
            total_complexity = 0
            for res in resolved_shapes.values():
                if res.is_visible and res.world_geometry:
                    total_complexity += len(res.world_geometry.exterior.coords)
                    for interior in res.world_geometry.interiors:
                        total_complexity += len(interior.coords)
            
            score = (len(critiques) * 10) + (total_complexity * 0.1)
            if score < best_score:
                best_score = score
                best_cycle_data = (svg_path, png_path, i)

            if approved:
                print("Art Director: APPROVED!")
                self.ledger_manager.set_status("completed")
                self._save_final(svg_path, png_path)
                return
            else:
                print(f"Art Director: {len(critiques)} critiques found.")
                for c in critiques:
                    self.ledger_manager.append_entry("director_critique", c.model_dump())

        print(f"\nMax cycles reached. Restoring best cycle {best_cycle_data[2]} with score {best_score:.2f}")
        self._save_final(best_cycle_data[0], best_cycle_data[1])
        self.ledger_manager.set_status("completed")

    def _save_final(self, svg_path: Path, png_path: Path):
        import shutil
        final_svg = self.ledger_manager.session_dir / "final.svg"
        final_png = self.ledger_manager.session_dir / "final.png"
        shutil.copy(svg_path, final_svg)
        shutil.copy(png_path, final_png)
        print(f"Final output saved to {final_svg}")

if __name__ == "__main__":
    import sys
    prompt = sys.argv[1] if len(sys.argv) > 1 else "A simple house with a chimney"
    pipeline = Pipeline()
    asyncio.run(pipeline.run(prompt))
