from typing import List, Dict, Set
from shapely.geometry import box
from ..engine.resolver import ResolvedShape
from ..engine.reporting import build_resolved_state
from ..models.ledger_schema import AuditorViolation
from ..semantics import classify_prompt, infer_role, is_attached_role, is_contained_role, STRUCTURAL_CHARACTER_ROLES

def audit_scene(resolved_shapes: Dict[str, ResolvedShape], prompt: str = "") -> List[AuditorViolation]:
    violations = []
    
    # 1. Zero-Mass and Bounds
    canvas_bounds = box(0, 0, 1000, 1000)
    
    # We only audit visible shapes for mass and bounds? 
    # Usually yes, but tools might also be checked. 
    # Let's check visible shapes first.
    
    sorted_ids = list(resolved_shapes.keys()) # Original script order
    
    for sid in sorted_ids:
        res = resolved_shapes[sid]
        if not res.is_visible or res.world_geometry is None:
            continue
            
        geom = res.world_geometry
        
        # Zero-Mass
        if geom.area < 1e-5:
            violations.append(AuditorViolation(
                id=sid,
                type="Zero-Mass",
                message=f"Shape '{sid}' has nearly zero area ({geom.area:.2e})."
            ))
            
        # Bounds
        if not canvas_bounds.contains(geom):
            overflow = _bounds_overflow(geom.bounds, canvas_bounds.bounds)
            violations.append(AuditorViolation(
                id=sid,
                type="Bounds",
                message=f"Shape '{sid}' extends outside the 1000x1000 canvas ({overflow})."
            ))

    # 2. Occlusion
    # Check if a lower shape (earlier in script) is entirely occluded by an upper shape.
    for i in range(len(sorted_ids)):
        sid_lower = sorted_ids[i]
        res_lower = resolved_shapes[sid_lower]
        if not res_lower.is_visible or res_lower.world_geometry is None or res_lower.shape_def.allow_occlusion:
            continue
            
        for j in range(i + 1, len(sorted_ids)):
            sid_upper = sorted_ids[j]
            res_upper = resolved_shapes[sid_upper]
            if not res_upper.is_visible or res_upper.world_geometry is None:
                continue
                
            if res_upper.world_geometry.contains(res_lower.world_geometry):
                violations.append(AuditorViolation(
                    id=sid_lower,
                    type="Redundant-Occlusion",
                    message=f"Shape '{sid_lower}' is entirely hidden behind '{sid_upper}'."
                ))
                break # Already occluded, no need to check other upper shapes

    violations.extend(_audit_relationships(resolved_shapes, prompt))
    return violations


def _audit_relationships(resolved_shapes: Dict[str, ResolvedShape], prompt: str) -> List[AuditorViolation]:
    violations: List[AuditorViolation] = []
    profile = classify_prompt(prompt)
    state = build_resolved_state(resolved_shapes, prompt)
    role_to_ids = _visible_role_map(resolved_shapes, prompt)

    for role in profile.required_roles:
        if role not in role_to_ids:
            violations.append(AuditorViolation(
                id=role,
                type="Missing-Role",
                message=f"Required role '{role}' is missing for prompt family '{profile.family}'."
            ))

    for shape in state["shapes"]:
        sid = shape["id"]
        role = shape["role"]
        if role in {"ear_left", "ear_right", "arm_left", "arm_right", "leg_left", "leg_right"}:
            if shape["height"] <= shape["width"]:
                violations.append(AuditorViolation(
                    id=sid,
                    type="Orientation",
                    message=f"Shape '{sid}' role '{role}' should be taller than wide; actual size is {shape['width']}x{shape['height']}."
                ))

    for rel in state["relationships"]:
        child_id = rel["child"]
        child_role = rel["child_role"]
        geometry_distance = rel["geometry_distance"]
        relation = rel["relation"]

        if is_attached_role(child_role) and geometry_distance > 12.0:
            violations.append(AuditorViolation(
                id=child_id,
                type="Relationship-Gap",
                message=(
                    f"Shape '{child_id}' role '{child_role}' is separated from parent '{rel['parent']}' "
                    f"by {geometry_distance} units; attached roles should touch or nearly touch."
                )
            ))

        if is_contained_role(child_role) and relation != "inside":
            violations.append(AuditorViolation(
                id=child_id,
                type="Containment",
                message=f"Shape '{child_id}' role '{child_role}' should be inside parent '{rel['parent']}', but relation is '{relation}'."
            ))

    if profile.family == "full_body_character":
        structural_components: Set[int] = set()
        structural_ids = []
        for shape in state["shapes"]:
            if shape["role"] in STRUCTURAL_CHARACTER_ROLES and shape["visible"] and shape["component"]:
                structural_components.add(shape["component"])
                structural_ids.append(shape["id"])
        if len(structural_components) > 1:
            violations.append(AuditorViolation(
                id="global",
                type="Connectivity",
                message=(
                    f"Full-body character structural shapes are split across {len(structural_components)} components "
                    f"({', '.join(structural_ids)}). Major body parts should form one connected figure."
                )
            ))

    return violations


def _visible_role_map(resolved_shapes: Dict[str, ResolvedShape], prompt: str) -> Dict[str, List[str]]:
    role_to_ids: Dict[str, List[str]] = {}
    for sid, res in resolved_shapes.items():
        if not res.is_visible or res.world_geometry is None or res.world_geometry.is_empty:
            continue
        role_to_ids.setdefault(infer_role(sid, prompt), []).append(sid)
    return role_to_ids


def _bounds_overflow(bounds, canvas_bounds) -> str:
    minx, miny, maxx, maxy = bounds
    cminx, cminy, cmaxx, cmaxy = canvas_bounds
    left = max(0.0, cminx - minx)
    top = max(0.0, cminy - miny)
    right = max(0.0, maxx - cmaxx)
    bottom = max(0.0, maxy - cmaxy)
    return f"left={left:.1f}, top={top:.1f}, right={right:.1f}, bottom={bottom:.1f}"
