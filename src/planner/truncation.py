from typing import Any, Dict, List
from ..models.ledger_schema import TransactionLedger, Cycle

def truncate_ledger(ledger: TransactionLedger, limit: int) -> str:
    """
    Truncates the ledger to fit within the context window limit.
    Strategy: 
    - Keep root_prompt.
    - Keep last 3 cycles in full.
    - For earlier cycles, keep only cycle_summary and violation IDs.
    """
    if not ledger.cycles:
        return ledger.model_dump_json()

    # Create a truncated copy of the ledger
    truncated_data = {
        "root_prompt": ledger.root_prompt,
        "status": ledger.status,
        "cycles": []
    }

    num_cycles = len(ledger.cycles)
    for i, cycle in enumerate(ledger.cycles):
        if i >= num_cycles - 3:
            # Full cycle
            truncated_data["cycles"].append(cycle.model_dump())
        else:
            # Truncated cycle
            truncated_cycle = {
                "index": cycle.index,
                "summary": cycle.summary,
                "entries": []
            }
            # Only keep critical errors in truncated entries if needed, 
            # but usually summary is enough for LLM to know context.
            # Let's keep just the IDs of violations as per plan.
            for entry in cycle.entries:
                if entry.type in ["auditor_violation", "engine_crash"]:
                    # Keep a minimal version of the error
                    truncated_cycle["entries"].append({
                        "type": entry.type,
                        "data": {"id": entry.data.get("id") if isinstance(entry.data, dict) else getattr(entry.data, "id", "unknown")}
                    })
            truncated_data["cycles"].append(truncated_cycle)

    import json
    return json.dumps(truncated_data, indent=2)
