from typing import Any, Dict, List

from .models.ledger_schema import AuditorViolation, DirectorCritique


PRIORITY = {
    "Schema": 0,
    "Zero-Mass": 1,
    "Bounds": 2,
    "Missing-Role": 3,
    "Relationship-Gap": 4,
    "Containment": 5,
    "Orientation": 6,
    "Connectivity": 7,
    "Redundant-Occlusion": 8,
    "Composite": 20,
}


def build_repair_packet(
    prompt: str,
    normalized_messages: List[Dict[str, str]],
    violations: List[AuditorViolation],
    critiques: List[DirectorCritique] | None = None,
) -> Dict[str, Any]:
    items: List[Dict[str, str]] = []

    for msg in normalized_messages:
        items.append({
            "source": "normalizer",
            "id": msg.get("id", "global"),
            "type": msg.get("type", "Schema"),
            "message": msg.get("message", ""),
        })

    for violation in violations:
        items.append({
            "source": "auditor",
            "id": violation.id,
            "type": violation.type,
            "message": violation.message,
        })

    for critique in critiques or []:
        items.append({
            "source": "vlm",
            "id": critique.id or "global",
            "type": "Visual",
            "message": critique.message,
        })

    if not any(item["type"] in {"Composite", "Schema"} for item in items):
        items.append({
            "source": "system",
            "id": "global",
            "type": "Composite",
            "message": "Use CSG composites in the next script: add difference/union/intersection operations for holes, cutouts, rings, clipped highlights, or merged same-color parts.",
        })

    items.sort(key=lambda item: PRIORITY.get(item["type"], 50))
    return {
        "prompt": prompt,
        "repair_priorities": items,
        "summary": _summary(items),
    }


def has_hard_blockers(violations: List[AuditorViolation], normalized_messages: List[Dict[str, str]]) -> bool:
    hard_types = {"Zero-Mass", "Bounds", "Schema"}
    return any(v.type in hard_types for v in violations)


def _summary(items: List[Dict[str, str]]) -> str:
    if not items:
        return "No repairs required."
    top = items[:5]
    return " | ".join(f"{item['id']}: {item['message']}" for item in top)
