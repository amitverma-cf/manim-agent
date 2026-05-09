import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Union
from shapely.affinity import translate, rotate, scale as shapely_scale
from shapely.geometry import Polygon, MultiPolygon
from ..models.script_schema import Shape, Anchor, OffsetCartesian, OffsetPolar
from ..utils.geometry import get_rotation_matrix, resolve_polar, get_anchor_point_local
from .primitives import create_circle, create_rectangle, create_capsule, create_polygon
from .boolean_ops import apply_boolean_op
from .smoothing import apply_smoothing

class ResolvedShape:
    def __init__(self, shape_def: Shape, geometry: Union[Polygon, MultiPolygon]):
        self.shape_def = shape_def
        self.local_geometry = geometry # Initial local geometry
        self.world_geometry: Optional[Union[Polygon, MultiPolygon]] = None
        self.origin: np.ndarray = np.array([500.0, 500.0]) # Default root
        self.rotation_matrix: np.ndarray = np.eye(2)
        self.total_scale: np.ndarray = np.array([1.0, 1.0])
        self.cumulative_angle: float = 0.0
        self.is_visible: bool = shape_def.is_visible

def resolve_scene(shapes: List[Shape]) -> Dict[str, ResolvedShape]:
    return _resolve_scene_v2(shapes)

def _resolve_scene_v2(shapes: List[Shape]) -> Dict[str, ResolvedShape]:
    resolved: Dict[str, ResolvedShape] = {}
    
    # 1. Initialize ResolvedShape objects and local geometries
    for s in shapes:
        geom = None
        if s.type == "circle":
            geom = create_circle(s.radius)
        elif s.type == "rectangle":
            geom = create_rectangle(s.width, s.height)
        elif s.type == "capsule":
            geom = create_capsule(s.width, s.height)
        elif s.type == "polygon":
            geom = create_polygon(s.points, s.initial_rotation)
        
        resolved[s.id] = ResolvedShape(s, geom)

    # --- PASS 1: POSITIONING (Anchors) ---
    pos_adj: Dict[str, List[str]] = {s.id: [] for s in shapes}
    pos_in_degree: Dict[str, int] = {s.id: 0 for s in shapes}
    for s in shapes:
        if s.anchor and s.anchor.target:
            t = s.anchor.target
            if t in pos_adj:
                pos_adj[t].append(s.id)
                pos_in_degree[s.id] += 1
    
    pos_queue = [sid for sid, deg in pos_in_degree.items() if deg == 0]
    pos_order = []
    while pos_queue:
        u = pos_queue.pop(0)
        pos_order.append(u)
        for v in pos_adj[u]:
            pos_in_degree[v] -= 1
            if pos_in_degree[v] == 0:
                pos_queue.append(v)
    
    # Process all shapes for positioning (even if cycle, we try)
    for sid in (pos_order + [s.id for s in shapes if s.id not in pos_order]):
        s_res = resolved[sid]
        s_def = s_res.shape_def
        target_id = s_def.anchor.target if s_def.anchor else None
        
        if not target_id:
            if not s_def.anchor:
                s_res.origin = np.array([500.0, 500.0])
            else:
                offset = s_def.anchor.offset
                if isinstance(offset, OffsetCartesian):
                    s_res.origin = np.array([offset.x, offset.y])
                else:
                    dx, dy = resolve_polar(offset.angle, offset.distance)
                    s_res.origin = np.array([500.0 + dx, 500.0 + dy])
            s_res.cumulative_angle = s_def.rotation
            s_res.rotation_matrix = get_rotation_matrix(s_res.cumulative_angle)
            s_res.total_scale = np.array(s_def.scale) if isinstance(s_def.scale, list) else np.array([s_def.scale, s_def.scale])
        else:
            if target_id in resolved:
                parent = resolved[target_id]
                # Anchor to parent's BASE geometry
                anchor_local = get_anchor_point_local(parent.local_geometry.bounds, s_def.anchor.point) if parent.local_geometry else (0,0)
                anchor_local_vec = np.array(anchor_local)
                global_anchor = parent.origin + (parent.rotation_matrix @ (anchor_local_vec * parent.total_scale))
                
                offset = s_def.anchor.offset
                if isinstance(offset, OffsetCartesian):
                    offset_resolved = np.array([offset.x, offset.y])
                else:
                    minx, miny, maxx, maxy = parent.local_geometry.bounds if parent.local_geometry else (-1,-1,1,1)
                    avg_radius = ((maxx-minx) + (maxy-miny)) / 4
                    dx, dy = resolve_polar(offset.angle, offset.distance * avg_radius)
                    offset_resolved = np.array([dx, dy])
                
                # CHILD ANCHOR SHIFT
                # Calculate where the child's anchor point is in its LOCAL space (centered at 0,0)
                child_anchor_local = get_anchor_point_local(s_res.local_geometry.bounds, s_def.anchor.child_point) if s_res.local_geometry else (0,0)
                child_anchor_vec = np.array(child_anchor_local)
                
                # Apply parent's scale/rotation to the offset
                world_offset = parent.rotation_matrix @ (offset_resolved * parent.total_scale)
                
                # Determine child's cumulative rotation/scale first
                s_res.cumulative_angle = parent.cumulative_angle + s_def.rotation
                s_res.rotation_matrix = get_rotation_matrix(s_res.cumulative_angle)
                s_res.total_scale = parent.total_scale * (np.array(s_def.scale) if isinstance(s_def.scale, list) else s_def.scale)

                # Shift origin so child's anchor aligns with target
                # origin + (child_rot @ (child_anchor * child_scale)) = global_anchor + world_offset
                s_res.origin = global_anchor + world_offset - (s_res.rotation_matrix @ (child_anchor_vec * s_res.total_scale))

    # --- PASS 2: GEOMETRY (Instantiate & Booleans) ---
    geom_adj: Dict[str, List[str]] = {s.id: [] for s in shapes}
    geom_in_degree: Dict[str, int] = {s.id: 0 for s in shapes}
    for s in shapes:
        deps = []
        if s.type == "instantiate": deps.append(s.source)
        for op in s.boolean_ops:
            tool_ids = op.with_ids if isinstance(op.with_ids, list) else [op.with_ids]
            deps.extend(tool_ids)
        for d in set(deps):
            if d in geom_adj:
                geom_adj[d].append(s.id)
                geom_in_degree[s.id] += 1
    
    geom_queue = [sid for sid, deg in geom_in_degree.items() if deg == 0]
    geom_order = []
    while geom_queue:
        u = geom_queue.pop(0)
        geom_order.append(u)
        for v in geom_adj[u]:
            geom_in_degree[v] -= 1
            if geom_in_degree[v] == 0:
                geom_queue.append(v)

    # Process all shapes for geometry (even if cycle, we try)
    for sid in (geom_order + [s.id for s in shapes if s.id not in geom_order]):
        s_res = resolved[sid]
        s_def = s_res.shape_def
        
        if s_def.type == "instantiate":
            source_res = resolved.get(s_def.source)
            if source_res and source_res.world_geometry:
                source_bounds = source_res.world_geometry.bounds
                scx, scy = (source_bounds[0]+source_bounds[2])/2, (source_bounds[1]+source_bounds[3])/2
                s_res.local_geometry = translate(source_res.world_geometry, -scx, -scy)
            else: s_res.local_geometry = create_circle(1.0)

        # Initial World Geometry (Pre-Boolean)
        if s_res.local_geometry:
            geom = s_res.local_geometry
            geom = shapely_scale(geom, s_res.total_scale[0], s_res.total_scale[1], origin=(0,0))
            geom = rotate(geom, s_res.cumulative_angle, origin=(0,0))
            geom = translate(geom, s_res.origin[0], s_res.origin[1])
            s_res.world_geometry = geom

        # Apply Booleans
        for op in s_def.boolean_ops:
            tool_ids = op.with_ids if isinstance(op.with_ids, list) else [op.with_ids]
            tool_geoms = [resolved[tid].world_geometry for tid in tool_ids if tid in resolved and resolved[tid].world_geometry]
            if s_res.world_geometry and tool_geoms:
                s_res.world_geometry = apply_boolean_op(s_res.world_geometry, op.type, tool_geoms)
                for tid in tool_ids:
                    if tid in resolved: resolved[tid].is_visible = False

        if s_def.smoothing and s_res.world_geometry:
            s_res.world_geometry = apply_smoothing(s_res.world_geometry, s_def.smoothing)

    return resolved
