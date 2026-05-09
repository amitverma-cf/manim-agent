import os
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Any, Literal
from .models.ledger_schema import TransactionLedger, Cycle, LedgerEntry, AuditorViolation, DirectorCritique, EngineCrash
from .models.script_schema import CSGScript

class LedgerManager:
    def __init__(self, output_root: str = "output"):
        self.output_root = Path(output_root)
        self.session_dir: Optional[Path] = None
        self.ledger_path: Optional[Path] = None
        self.ledger: Optional[TransactionLedger] = None

    def initialize_ledger(self, prompt: str):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_prompt = "".join(x for x in prompt[:30] if x.isalnum() or x in " -_").strip()
        self.session_dir = self.output_root / f"{timestamp}_{safe_prompt}"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        (self.session_dir / "cycles").mkdir(exist_ok=True)
        
        self.ledger_path = self.session_dir / "ledger.json"
        self.ledger = TransactionLedger(root_prompt=prompt)
        self._persist()

    def _persist(self):
        if self.ledger and self.ledger_path:
            with open(self.ledger_path, "w") as f:
                f.write(self.ledger.model_dump_json(indent=2))

    def start_new_cycle(self) -> Cycle:
        index = len(self.ledger.cycles)
        cycle = Cycle(index=index)
        self.ledger.cycles.append(cycle)
        self._persist()
        return cycle

    def append_entry(
        self,
        entry_type: Literal[
            "script",
            "normalized_script",
            "resolved_state",
            "repair_packet",
            "auditor_violation",
            "director_critique",
            "engine_crash",
            "thinking",
            "prompt_classification",
        ],
        data: Any
    ):
        if not self.ledger or not self.ledger.cycles:
            raise RuntimeError("Ledger not initialized or no active cycle.")
        
        current_cycle = self.ledger.cycles[-1]
        
        # Wrap data in appropriate model if needed
        if entry_type == "script":
            if isinstance(data, CSGScript):
                current_cycle.summary = data.cycle_summary
                data = data.model_dump(by_alias=True)
        
        entry = LedgerEntry(type=entry_type, data=data)
        current_cycle.entries.append(entry)
        self._persist()

    def update_cycle_outputs(self, svg_path: str, png_path: str):
        if self.ledger and self.ledger.cycles:
            self.ledger.cycles[-1].output_files = {"svg": svg_path, "png": png_path}
            self._persist()

    def set_status(self, status: Literal["active", "completed", "failed"]):
        if self.ledger:
            self.ledger.status = status
            self._persist()

    def serialize_for_llm(self, context_window_limit: int = 100000) -> str:
        # Basic serialization for now. 
        # Truncation logic will be implemented in src/planner/truncation.py
        from .planner.truncation import truncate_ledger
        return truncate_ledger(self.ledger, context_window_limit)

    def get_current_cycle_dir(self) -> Path:
        if not self.session_dir:
            raise RuntimeError("Session dir not initialized.")
        return self.session_dir / "cycles"
