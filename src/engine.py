import skia
import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Union
from .models import Shape, Anchor
from .utils import get_rotation_matrix, get_anchor_point_local

def apply_boolean_op(target: skia.Path, op_name: str, tools: List[skia.Path]) -> skia.Path:
    """Performs Skia PathOps: Union, Difference, Intersection."""
    op_map = {
        "union": skia.kUnion_PathOp,
        "difference": skia.kDifference_PathOp,
        "intersection": skia.kIntersect_PathOp
    }
    op = op_map.get(op_name)
    if op is None: return target

    result = skia.Path(target)
    for tool in tools:
        temp = skia.Path()
        if skia.Op(result, tool, op, temp):
            result = temp
    return result

import re

def create_bezier_path(d: str) -> skia.Path:
    """Parses an SVG path string manually as a fallback for missing Skia APIs."""
    path = skia.Path()
    if not d: return path

    cmd_regex = r'([MmLlHhVvCcSsQqTtAaZz])'
    num_regex = r'-?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?'
    
    parts = re.split(cmd_regex, d)
    curr_x, curr_y = 0.0, 0.0
    start_x, start_y = 0.0, 0.0
    
    for i in range(1, len(parts), 2):
        cmd = parts[i]
        args = [float(n) for n in re.findall(num_regex, parts[i+1])]
        is_rel = cmd.islower()
        cmd_type = cmd.upper()
        
        def get_pt(idx, relative=False):
            if idx + 1 >= len(args): return curr_x, curr_y
            x = args[idx] + (curr_x if relative else 0)
            y = args[idx+1] + (curr_y if relative else 0)
            return x, y

        arg_idx = 0
        # Basic loop to handle multiple argument sets (implicit lines/curves)
        while arg_idx < len(args) or cmd_type == 'Z':
            if cmd_type == 'M':
                curr_x, curr_y = get_pt(arg_idx, is_rel)
                path.moveTo(curr_x, curr_y)
                start_x, start_y = curr_x, curr_y
                arg_idx += 2
                cmd_type = 'L' # Subsequent pairs are lines
            elif cmd_type == 'L':
                curr_x, curr_y = get_pt(arg_idx, is_rel)
                path.lineTo(curr_x, curr_y)
                arg_idx += 2
            elif cmd_type == 'H':
                curr_x = args[arg_idx] + (curr_x if is_rel else 0)
                path.lineTo(curr_x, curr_y)
                arg_idx += 1
            elif cmd_type == 'V':
                curr_y = args[arg_idx] + (curr_y if is_rel else 0)
                path.lineTo(curr_x, curr_y)
                arg_idx += 1
            elif cmd_type == 'Q':
                cx, cy = get_pt(arg_idx, is_rel)
                tx, ty = get_pt(arg_idx+2, is_rel)
                path.quadTo(cx, cy, tx, ty)
                curr_x, curr_y = tx, ty
                arg_idx += 4
            elif cmd_type == 'C':
                c1x, c1y = get_pt(arg_idx, is_rel)
                c2x, c2y = get_pt(arg_idx+2, is_rel)
                tx, ty = get_pt(arg_idx+4, is_rel)
                path.cubicTo(c1x, c1y, c2x, c2y, tx, ty)
                curr_x, curr_y = tx, ty
                arg_idx += 6
            elif cmd_type == 'Z':
                path.close()
                curr_x, curr_y = start_x, start_y
                break
            else:
                break # Unsupported or end of args
    
    # Path Centering
    if not path.isEmpty():
        bounds = path.getBounds()
        cx, cy = bounds.centerX(), bounds.centerY()
        matrix = skia.Matrix()
        matrix.setTranslate(-cx, -cy)
        path.transform(matrix)
    
    return path

class ResolvedShape:
    def __init__(self, s: Shape, g: skia.Path):
        self.shape_def = s
        self.local_geometry = g # Centered path
        self.world_geometry: Optional[skia.Path] = None
        self.origin = np.array([500.0, 500.0], dtype=float)
        self.rotation_degrees = 0.0
        self.total_scale = np.array([1.0, 1.0], dtype=float)
        self.is_visible = s.is_visible

def resolve_scene(shapes: List[Shape]) -> Tuple[Dict[str, ResolvedShape], List[Dict[str, str]]]:
    resolved: Dict[str, ResolvedShape] = {}
    errors = []

    # 1. Initialize local geometries
    for s in shapes:
        p = create_bezier_path(s.d)
        resolved[s.id] = ResolvedShape(s, p)

    # 2. Topological Sort for Anchors
    adj, deg = {s.id: [] for s in shapes}, {s.id: 0 for s in shapes}
    for s in shapes:
        if s.anchor and s.anchor.target in adj:
            adj[s.anchor.target].append(s.id)
            deg[s.id] += 1
            
    q = [sid for sid, d in deg.items() if d == 0]
    order = []
    while q:
        u = q.pop(0); order.append(u)
        for v in adj[u]:
            deg[v] -= 1
            if deg[v] == 0: q.append(v)

    # 3. Process Positioning
    for sid in order:
        res = resolved[sid]
        sd = res.shape_def
        a = sd.anchor
        
        if not a or not a.target:
            res.origin = np.array([float(a.offset_x) if a else 500.0, 
                                   float(a.offset_y) if a else 500.0], dtype=float)
            res.rotation_degrees = float(sd.rotation)
            s_val = sd.scale
            res.total_scale = np.array(s_val, dtype=float) if isinstance(s_val, list) else np.array([float(s_val), float(s_val)], dtype=float)
        elif a.target in resolved:
            parent = resolved[a.target]
            # Convert skia.Rect to tuple for util helper
            pb = parent.local_geometry.getBounds()
            parent_bounds = (pb.fLeft, pb.fTop, pb.fRight, pb.fBottom)
            
            al_raw = get_anchor_point_local(parent_bounds, a.point)
            al_vec = np.array([al_raw[0], al_raw[1]], dtype=float)
            
            # Global Anchor (Parent Space)
            rot_rad = np.radians(parent.rotation_degrees)
            c, s_rad = np.cos(rot_rad), np.sin(rot_rad)
            p_rot_mat = np.array([[c, -s_rad], [s_rad, c]])
            
            ga = parent.origin + (p_rot_mat @ (al_vec * parent.total_scale))
            
            # Child Anchor
            cb = res.local_geometry.getBounds()
            child_bounds = (cb.fLeft, cb.fTop, cb.fRight, cb.fBottom)
            cal_raw = get_anchor_point_local(child_bounds, a.child_point)
            cav = np.array([cal_raw[0], cal_raw[1]], dtype=float)
            
            res.rotation_degrees = parent.rotation_degrees + float(sd.rotation)
            sc_val = sd.scale
            sc_vec = np.array(sc_val, dtype=float) if isinstance(sc_val, list) else np.array([float(sc_val), float(sc_val)], dtype=float)
            res.total_scale = parent.total_scale * sc_vec
            
            # World offset calculation
            off_vec = np.array([float(a.offset_x), float(a.offset_y)], dtype=float)
            
            res_rot_rad = np.radians(res.rotation_degrees)
            rc, rs = np.cos(res_rot_rad), np.sin(res_rot_rad)
            res_rot_mat = np.array([[rc, -rs], [rs, rc]])
            
            res.origin = ga + (p_rot_mat @ (off_vec * parent.total_scale)) - (res_rot_mat @ (cav * res.total_scale))

    # 4. Process Booleans and Final World Geometry
    # (Topological sort for booleans omitted for brevity in this compression, assuming flat or sequential deps)
    for sid in order:
        res = resolved[sid]
        if res.local_geometry.isEmpty(): continue
        
        matrix = skia.Matrix()
        matrix.setRotate(res.rotation_degrees)
        matrix.postScale(res.total_scale[0], res.total_scale[1])
        matrix.postTranslate(res.origin[0], res.origin[1])
        
        world_path = skia.Path(res.local_geometry)
        world_path.transform(matrix)
        res.world_geometry = world_path

    # Apply Booleans
    for s in shapes:
        res = resolved[s.id]
        if s.boolean_ops:
            tool_paths = []
            for op in s.boolean_ops:
                ids = [op.with_ids] if isinstance(op.with_ids, str) else op.with_ids
                for tid in ids:
                    if tid in resolved and resolved[tid].world_geometry:
                        tool_paths.append(resolved[tid].world_geometry)
                
                if tool_paths:
                    res.world_geometry = apply_boolean_op(res.world_geometry, op.type, tool_paths)
                    # Hide tools
                    for tid in ids:
                        if tid in resolved: resolved[tid].is_visible = False

    return resolved, errors
