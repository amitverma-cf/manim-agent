import skia
import numpy as np
import re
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

def create_bezier_path(d: str) -> skia.Path:
    """Parses an SVG path string manually and converts S, T, A to native Skia commands."""
    path = skia.Path()
    if not d: return path

    cmd_regex = r'([MmLlHhVvCcSsQqTtAaZz])'
    num_regex = r'-?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?'
    
    parts = re.split(cmd_regex, d)
    curr_x, curr_y = 0.0, 0.0
    start_x, start_y = 0.0, 0.0
    last_cx, last_cy = 0.0, 0.0 # Last control point
    last_cmd = ''
    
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
        while arg_idx < len(args) or cmd_type == 'Z':
            if cmd_type == 'M':
                curr_x, curr_y = get_pt(arg_idx, is_rel)
                path.moveTo(curr_x, curr_y)
                start_x, start_y = curr_x, curr_y
                arg_idx += 2
                cmd_type = 'L'
                last_cmd = 'M'
            elif cmd_type == 'L':
                curr_x, curr_y = get_pt(arg_idx, is_rel)
                path.lineTo(curr_x, curr_y)
                arg_idx += 2
                last_cmd = 'L'
            elif cmd_type == 'H':
                curr_x = args[arg_idx] + (curr_x if is_rel else 0)
                path.lineTo(curr_x, curr_y)
                arg_idx += 1
                last_cmd = 'H'
            elif cmd_type == 'V':
                curr_y = args[arg_idx] + (curr_y if is_rel else 0)
                path.lineTo(curr_x, curr_y)
                arg_idx += 1
                last_cmd = 'V'
            elif cmd_type == 'Q':
                cx, cy = get_pt(arg_idx, is_rel)
                tx, ty = get_pt(arg_idx+2, is_rel)
                path.quadTo(cx, cy, tx, ty)
                last_cx, last_cy = cx, cy
                curr_x, curr_y = tx, ty
                arg_idx += 4
                last_cmd = 'Q'
            elif cmd_type == 'T':
                if last_cmd in ['Q', 'T']:
                    cx, cy = 2 * curr_x - last_cx, 2 * curr_y - last_cy
                else:
                    cx, cy = curr_x, curr_y
                tx, ty = get_pt(arg_idx, is_rel)
                path.quadTo(cx, cy, tx, ty)
                last_cx, last_cy = cx, cy
                curr_x, curr_y = tx, ty
                arg_idx += 2
                last_cmd = 'T'
            elif cmd_type == 'C':
                c1x, c1y = get_pt(arg_idx, is_rel)
                c2x, c2y = get_pt(arg_idx+2, is_rel)
                tx, ty = get_pt(arg_idx+4, is_rel)
                path.cubicTo(c1x, c1y, c2x, c2y, tx, ty)
                last_cx, last_cy = c2x, c2y
                curr_x, curr_y = tx, ty
                arg_idx += 6
                last_cmd = 'C'
            elif cmd_type == 'S':
                if last_cmd in ['C', 'S']:
                    c1x, c1y = 2 * curr_x - last_cx, 2 * curr_y - last_cy
                else:
                    c1x, c1y = curr_x, curr_y
                c2x, c2y = get_pt(arg_idx, is_rel)
                tx, ty = get_pt(arg_idx+2, is_rel)
                path.cubicTo(c1x, c1y, c2x, c2y, tx, ty)
                last_cx, last_cy = c2x, c2y
                curr_x, curr_y = tx, ty
                arg_idx += 4
                last_cmd = 'S'
            elif cmd_type == 'A':
                rx, ry = args[arg_idx], args[arg_idx+1]
                rot = args[arg_idx+2]
                large = bool(args[arg_idx+3])
                sweep = bool(args[arg_idx+4])
                tx, ty = get_pt(arg_idx+5, is_rel)
                
                arc_size = skia.Path.ArcSize.kLarge_ArcSize if large else skia.Path.ArcSize.kSmall_ArcSize
                direction = skia.PathDirection.kCW if sweep else skia.PathDirection.kCCW
                
                path.arcTo(rx, ry, rot, arc_size, direction, tx, ty)
                curr_x, curr_y = tx, ty
                arg_idx += 7
                last_cmd = 'A'
            elif cmd_type == 'Z':
                path.close()
                curr_x, curr_y = start_x, start_y
                arg_idx += 1 
                last_cmd = 'Z'
                if arg_idx >= len(args): break
            else:
                break 
    return path

class ResolvedShape:
    def __init__(self, s: Shape, g: skia.Path):
        self.shape_def = s
        self.local_geometry = g
        self.world_geometry: Optional[skia.Path] = None
        self.origin = np.array([0.0, 0.0], dtype=float)
        self.rotation_degrees = 0.0
        self.total_scale = np.array([1.0, 1.0], dtype=float)
        self.is_visible = s.is_visible

def resolve_scene(shapes: List[Shape]) -> Tuple[Dict[str, ResolvedShape], List[Dict[str, str]]]:
    resolved: Dict[str, ResolvedShape] = {}
    errors = []

    for s in shapes:
        try:
            p = create_bezier_path(s.d)
            resolved[s.id] = ResolvedShape(s, p)
        except Exception as e:
            raise ValueError(f"Shape '{s.id}' geometry error: {e}")

    # Topological Sort for Anchors (Cycle Detection)
    adj, deg = {s.id: [] for s in shapes}, {s.id: 0 for s in shapes}
    for s in shapes:
        if s.anchor and s.anchor.target:
            if s.anchor.target in adj:
                adj[s.anchor.target].append(s.id)
                deg[s.id] += 1
            
    q = [sid for sid, d in deg.items() if d == 0]
    order = []
    while q:
        u = q.pop(0); order.append(u)
        for v in adj[u]:
            deg[v] -= 1
            if deg[v] == 0: q.append(v)
            
    if len(order) < len(shapes):
        raise ValueError("Circular dependency detected in anchors! Ensure shapes do not anchor to each other cyclically.")

    # Processing Positioning
    for sid in order:
        res = resolved[sid]
        sd = res.shape_def
        a = sd.anchor
        
        if not a or not a.target or a.target not in resolved:
            res.origin = np.array([float(a.offset_x) if a else 0.0, 
                                   float(a.offset_y) if a else 0.0], dtype=float)
            res.rotation_degrees = float(sd.rotation)
            s_val = sd.scale
            res.total_scale = np.array(s_val, dtype=float) if isinstance(s_val, list) else np.array([float(s_val), float(s_val)], dtype=float)
        else:
            parent = resolved[a.target]
            if parent.world_geometry:
                pb = parent.world_geometry.getBounds()
            else:
                pb = parent.local_geometry.getBounds()
            
            parent_bounds = (pb.fLeft, pb.fTop, pb.fRight, pb.fBottom)
            ga_raw = get_anchor_point_local(parent_bounds, a.point)
            ga = np.array([ga_raw[0], ga_raw[1]], dtype=float)
            
            cb = res.local_geometry.getBounds()
            child_local_bounds = (cb.fLeft, cb.fTop, cb.fRight, cb.fBottom)
            cla_raw = get_anchor_point_local(child_local_bounds, a.child_point)
            cla = np.array([cla_raw[0], cla_raw[1]], dtype=float)
            
            res.rotation_degrees = parent.rotation_degrees + float(sd.rotation)
            sc_val = sd.scale
            sc_vec = np.array(sc_val, dtype=float) if isinstance(sc_val, list) else np.array([float(sc_val), float(sc_val)], dtype=float)
            res.total_scale = parent.total_scale * sc_vec
            
            off_vec = np.array([float(a.offset_x), float(a.offset_y)], dtype=float)
            res.origin = ga + off_vec - cla

    # Final World Geometry
    for sid in order:
        res = resolved[sid]
        if res.local_geometry.isEmpty(): continue
        
        cb = res.local_geometry.getBounds()
        sd = res.shape_def
        a = sd.anchor
        if a and a.target:
            child_local_bounds = (cb.fLeft, cb.fTop, cb.fRight, cb.fBottom)
            cla_raw = get_anchor_point_local(child_local_bounds, a.child_point)
            cx, cy = cla_raw[0], cla_raw[1]
        else:
            cx, cy = cb.centerX(), cb.centerY()
        
        matrix = skia.Matrix()
        matrix.setTranslate(-cx, -cy)
        matrix.postRotate(res.rotation_degrees)
        matrix.postScale(res.total_scale[0], res.total_scale[1])
        matrix.postTranslate(res.origin[0] + cx, res.origin[1] + cy)
        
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
                    for tid in ids:
                        if tid in resolved: resolved[tid].is_visible = False

    return resolved, errors
