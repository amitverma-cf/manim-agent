import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Union
from shapely.affinity import translate, rotate, scale as shapely_scale
from shapely.geometry import Polygon
from ..models.script_schema import Shape, Anchor, OffsetCartesian, OffsetPolar
from ..utils.geometry import get_rotation_matrix, resolve_polar, get_anchor_point_local
from .primitives import create_circle, create_rectangle, create_capsule, create_polygon
from .boolean_ops import apply_boolean_op
from .smoothing import apply_smoothing

class ResolvedShape:
    def __init__(self, shape_def: Shape, geometry: Polygon):
        self.shape_def = shape_def
        self.local_geometry = geometry # Initial local geometry
        self.world_geometry: Optional[Polygon] = None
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
        # Instantiate geom is resolved in Pass 3
        
        resolved[s.id] = ResolvedShape(s, geom)

    # 2. Resolve World Positioning (Iterative)
    remaining = set(resolved.keys())
    while remaining:
        progress = False
        for sid in list(remaining):
            s_res = resolved[sid]
            s_def = s_res.shape_def
            
            target_id = s_def.anchor.target if s_def.anchor else None
            
            if target_id is None:
                # Root placement
                s_res.origin = np.array([500.0, 500.0])
                s_res.cumulative_angle = s_def.rotation
                s_res.rotation_matrix = get_rotation_matrix(s_res.cumulative_angle)
                if isinstance(s_def.scale, list):
                    s_res.total_scale = np.array(s_def.scale)
                else:
                    s_res.total_scale = np.array([s_def.scale, s_def.scale])
                remaining.remove(sid)
                progress = True
            elif target_id in resolved and target_id not in remaining:
                parent = resolved[target_id]
                
                # Use parent's base geometry for anchoring
                # If parent is Instantiate, its local_geometry might be None until Pass 3,
                # which is a problem. Standard CSG anchors to primitives.
                if parent.local_geometry is None:
                    # Parent is an Instantiate, use a dummy 1x1 bbox if not yet resolved?
                    # Or wait for it. But Instantiate needs World Geometry to be resolved.
                    # This implies Instantiate source must NOT be an anchor target for itself or descendants?
                    # Let's assume parent must have local_geometry.
                    continue

                anchor_local = get_anchor_point_local(parent.local_geometry.bounds, s_def.anchor.point)
                anchor_local_vec = np.array(anchor_local)
                
                global_anchor = parent.origin + (parent.rotation_matrix @ (anchor_local_vec * parent.total_scale))
                
                offset = s_def.anchor.offset
                if isinstance(offset, OffsetCartesian):
                    minx, miny, maxx, maxy = parent.local_geometry.bounds
                    offset_resolved = np.array([offset.x * (maxx-minx), offset.y * (maxy-miny)])
                else:
                    minx, miny, maxx, maxy = parent.local_geometry.bounds
                    avg_radius = ((maxx-minx) + (maxy-miny)) / 4
                    dx, dy = resolve_polar(offset.angle, offset.distance * avg_radius)
                    offset_resolved = np.array([dx, dy])
                
                s_res.origin = global_anchor + (parent.rotation_matrix @ (offset_resolved * parent.total_scale))
                s_res.cumulative_angle = parent.cumulative_angle + s_def.rotation
                s_res.rotation_matrix = parent.rotation_matrix @ get_rotation_matrix(s_def.rotation)
                if isinstance(s_def.scale, list):
                    s_res.total_scale = parent.total_scale * np.array(s_def.scale)
                else:
                    s_res.total_scale = parent.total_scale * s_def.scale
                
                remaining.remove(sid)
                progress = True
        
        if not progress: break # Cycle or missing target

    # 2. Initial World Geometry (Pre-Boolean)
    for sid, s_res in resolved.items():
        if s_res.local_geometry:
            geom = s_res.local_geometry
            geom = shapely_scale(geom, s_res.total_scale[0], s_res.total_scale[1], origin=(0,0))
            geom = rotate(geom, s_res.cumulative_angle, origin=(0,0))
            geom = translate(geom, s_res.origin[0], s_res.origin[1])
            s_res.world_geometry = geom

    # 3. Apply Booleans and Smoothing in Script Order
    # This allows shapes later in the script to use results of shapes earlier.
    for s_def in shapes:
        s_res = resolved[s_def.id]
        
        # Handle Instantiation
        if s_def.type == "instantiate":
            source_res = resolved[s_def.source]
            # Copy source's current world geometry
            s_res.local_geometry = source_res.world_geometry # This is already in world space
            # Reset transforms for Instantiate? 
            # Plan says: "applies the new anchor, rotation, scale, and style overrides."
            # This is weird because source is already in world space.
            # Usually Instantiate means "take the shape of A and put it at B".
            # So s_res.local_geometry should be source_res.world_geometry CENTERED at (0,0)?
            # Yes, that makes more sense.
            source_bounds = source_res.world_geometry.bounds
            scx = (source_bounds[0] + source_bounds[2]) / 2
            scy = (source_bounds[1] + source_bounds[3]) / 2
            s_res.local_geometry = translate(source_res.world_geometry, -scx, -scy)
            
            # Re-calculate world geometry based on new position
            geom = s_res.local_geometry
            geom = shapely_scale(geom, s_res.total_scale[0], s_res.total_scale[1], origin=(0,0))
            geom = rotate(geom, s_res.cumulative_angle, origin=(0,0))
            geom = translate(geom, s_res.origin[0], s_res.origin[1])
            s_res.world_geometry = geom

        # Apply Booleans
        for op in s_def.boolean_ops:
            tool_ids = op.with_ids if isinstance(op.with_ids, list) else [op.with_ids]
            tool_geoms = [resolved[tid].world_geometry for tid in tool_ids if tid in resolved]
            s_res.world_geometry = apply_boolean_op(s_res.world_geometry, op.type, tool_geoms)
            # Mark tool shapes as invisible as per plan
            for tid in tool_ids:
                if tid in resolved:
                    resolved[tid].is_visible = False

        # Apply Smoothing
        if s_def.smoothing:
            s_res.world_geometry = apply_smoothing(s_res.world_geometry, s_def.smoothing)

    return resolved
