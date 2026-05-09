from typing import List, Optional, Union, Dict, Any, Literal
from pydantic import BaseModel, Field
from .script_schema import CSGScript

class AuditorViolation(BaseModel):
    id: str
    type: Literal[
        "Zero-Mass",
        "Bounds",
        "Redundant-Occlusion",
        "Relationship-Gap",
        "Containment",
        "Orientation",
        "Missing-Role",
        "Connectivity",
        "Schema",
    ]
    message: str

class DirectorCritique(BaseModel):
    id: Optional[str] = None # None for global critique
    message: str

class EngineCrash(BaseModel):
    id: Optional[str] = None
    exception: str
    message: str

class LedgerEntry(BaseModel):
    type: Literal[
        "script",
        "normalized_script",
        "resolved_state",
        "repair_packet",
        "auditor_violation",
        "director_critique",
        "engine_crash",
        "thinking",
        "prompt_classification",
    ]
    data: Any # Will be one of the above models or dict

class Cycle(BaseModel):
    index: int
    summary: Optional[str] = None
    entries: List[LedgerEntry] = Field(default_factory=list)
    output_files: Dict[str, str] = Field(default_factory=dict) # e.g. {"svg": "path/to/svg", "png": "path/to/png"}

class TransactionLedger(BaseModel):
    root_prompt: str
    status: Literal["active", "completed", "failed"] = "active"
    cycles: List[Cycle] = Field(default_factory=list)
    final_output: Optional[str] = None
