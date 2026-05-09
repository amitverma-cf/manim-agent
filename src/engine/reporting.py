from typing import Any, Dict, List, Tuple

import numpy as np

from ..models.script_schema import OffsetCartesian, OffsetPolar
from ..semantics import infer_role
from ..utils.geometry import get_anchor_point_local
from .resolver import ResolvedShape


def build_resolved_state(resolved_shapes: Dict[str, ResolvedShape], prompt: str = "") -> Dict[str, Any]:
    shapes = []
    relationships = []
    component_ids = _component_ids(resolved_shapes)

    for sid, res in resolved_shapes.items():
        shape_def = res.shape_def
        world = res.world_geometry
        bounds = list(world.bounds) if world is not None and not world.is_empty else None
        width = bounds[2] - bounds[0] if bounds else 0.0
        height = bounds[3] - bounds[1] if bounds else 0.0
        center = [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2] if bounds else list(res.origin)
        role = infer_role(sid, prompt)
        parent_id = shape_def.anchor.target if shape_def.anchor else ""

        shapes.append({
            "id": sid,
            "type": shape_def.type,
            "role": role,
            "visible": res.is_visible,
            "parent": parent_id,
            "bounds": _round_list(bounds),
            "center": _round_list(center),
            "width": round(width, 2),
            "height": round(height, 2),
            "area": round(world.area, 2) if world is not None else 0.0,
            "rotation": round(res.cumulative_angle, 2),
            "component": component_ids.get(sid),
        })

        if parent_id and parent_id in resolved_shapes:
            relationships.append(_relationship_report(sid, res, resolved_shapes[parent_id], prompt))

    return {
        "shapes": shapes,
        "relationships": relationships,
        "components": _component_summary(resolved_shapes, component_ids),
    }


def anchor_world_point(res: ResolvedShape, point_name: str) -> Tuple[float, float]:
    if res.local_geometry is None:
        return float(res.origin[0]), float(res.origin[1])
    local = np.array(get_anchor_point_local(res.local_geometry.bounds, point_name))
    world = res.origin + (res.rotation_matrix @ (local * res.total_scale))
    return float(world[0]), float(world[1])


def _relationship_report(child_id: str, child: ResolvedShape, parent: ResolvedShape, prompt: str) -> Dict[str, Any]:
    anchor = child.shape_def.anchor
    parent_point = anchor_world_point(parent, anchor.point)
    child_point = anchor_world_point(child, anchor.child_point)
    anchor_distance = _distance(parent_point, child_point)
    geometry_distance = 0.0
    relation = "unknown"

    if child.world_geometry is not None and parent.world_geometry is not None:
        geometry_distance = child.world_geometry.distance(parent.world_geometry)
        if parent.world_geometry.contains(child.world_geometry):
            relation = "inside"
        elif child.world_geometry.intersects(parent.world_geometry):
            relation = "intersects"
        elif geometry_distance <= 8.0:
            relation = "near"
        else:
            relation = "separated"

    return {
        "child": child_id,
        "parent": parent.shape_def.id,
        "child_role": infer_role(child_id, prompt),
        "parent_role": infer_role(parent.shape_def.id, prompt),
        "parent_anchor": anchor.point,
        "child_anchor": anchor.child_point,
        "offset": _offset_to_dict(anchor.offset),
        "parent_anchor_world": _round_list(parent_point),
        "child_anchor_world": _round_list(child_point),
        "anchor_distance": round(anchor_distance, 2),
        "geometry_distance": round(geometry_distance, 2),
        "relation": relation,
    }


def _component_ids(resolved_shapes: Dict[str, ResolvedShape], tolerance: float = 6.0) -> Dict[str, int]:
    visible = [
        sid for sid, res in resolved_shapes.items()
        if res.is_visible and res.world_geometry is not None and not res.world_geometry.is_empty
    ]
    parent = {sid: sid for sid in visible}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i, sid_a in enumerate(visible):
        geom_a = resolved_shapes[sid_a].world_geometry
        for sid_b in visible[i + 1:]:
            geom_b = resolved_shapes[sid_b].world_geometry
            if geom_a.distance(geom_b) <= tolerance:
                union(sid_a, sid_b)

    roots: Dict[str, int] = {}
    ids: Dict[str, int] = {}
    for sid in visible:
        root = find(sid)
        if root not in roots:
            roots[root] = len(roots) + 1
        ids[sid] = roots[root]
    return ids


def _component_summary(resolved_shapes: Dict[str, ResolvedShape], component_ids: Dict[str, int]) -> List[Dict[str, Any]]:
    groups: Dict[int, List[str]] = {}
    for sid, cid in component_ids.items():
        groups.setdefault(cid, []).append(sid)
    return [{"id": cid, "shapes": sids, "count": len(sids)} for cid, sids in sorted(groups.items())]


def _offset_to_dict(offset: Any) -> Dict[str, float]:
    if isinstance(offset, OffsetCartesian):
        return {"x": round(offset.x, 2), "y": round(offset.y, 2)}
    if isinstance(offset, OffsetPolar):
        return {"angle": round(offset.angle, 2), "distance": round(offset.distance, 2)}
    return {}


def _distance(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _round_list(values: Any) -> Any:
    if values is None:
        return None
    return [round(float(v), 2) for v in values]
