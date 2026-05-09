from typing import List, Dict
from shapely.geometry import box
from ..engine.resolver import ResolvedShape
from ..models.ledger_schema import AuditorViolation

def audit_scene(resolved_shapes: Dict[str, ResolvedShape]) -> List[AuditorViolation]:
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
            violations.append(AuditorViolation(
                id=sid,
                type="Bounds",
                message=f"Shape '{sid}' extends outside the 1000x1000 canvas."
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
                
    return violations
