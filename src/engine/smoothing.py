import numpy as np
from shapely.geometry import Polygon, MultiPolygon
from typing import List, Tuple, Optional, Union
from ..models.script_schema import SmoothingPolicy

def apply_smoothing(geom: Union[Polygon, MultiPolygon], policy: SmoothingPolicy) -> Union[Polygon, MultiPolygon]:
    if not geom or policy.intensity <= 0:
        return geom
    
    if geom.geom_type == 'MultiPolygon':
        from shapely.ops import unary_union
        return unary_union([apply_smoothing(g, policy) for g in geom.geoms])
    
    # Handle single Polygon
    # Smooth exterior
    new_exterior = _smooth_coords(list(geom.exterior.coords), policy)
    
    # Smooth interiors
    new_interiors = []
    for interior in geom.interiors:
        new_interiors.append(_smooth_coords(list(interior.coords), policy))
        
    return Polygon(new_exterior, new_interiors)

def _smooth_coords(coords: List[Tuple[float, float]], policy: SmoothingPolicy) -> List[Tuple[float, float]]:
    if len(coords) < 3:
        return coords
        
    is_closed = coords[0] == coords[-1]
    pts = coords[:-1] if is_closed else coords
    
    new_pts = []
    n = len(pts)
    
    for i in range(n):
        p_prev = np.array(pts[(i - 1) % n])
        p_curr = np.array(pts[i])
        p_next = np.array(pts[(i + 1) % n])
        
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        
        len1 = np.linalg.norm(v1)
        len2 = np.linalg.norm(v2)
        
        if len1 < 2.0 or len2 < 2.0:
            new_pts.append(tuple(p_curr))
            continue
            
        # Angle Thresholding
        dot = np.dot(v1, v2) / (len1 * len2)
        dot = np.clip(dot, -1.0, 1.0)
        angle_rad = np.arccos(dot)
        angle_deg = np.degrees(angle_rad)
        
        # Cross product to determine convex/concave
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        is_convex = cross < 0 # Assuming CW 
        
        skip = False
        if policy.type == "convex_only" and not is_convex: skip = True
        if policy.type == "concave_only" and is_convex: skip = True
        if policy.type == "angle_threshold":
            if policy.angle_range:
                if not (policy.angle_range[0] <= angle_deg <= policy.angle_range[1]):
                    skip = True
        
        if skip:
            new_pts.append(tuple(p_curr))
            continue
            
        # Calculate Radius
        max_r = min(len1, len2) / 2
        r = policy.intensity * max_r
        
        t1 = r / len1
        t2 = r / len2
        
        p1 = p_curr + v1 * t1
        p2 = p_curr + v2 * t2
        
        new_pts.append(tuple(p1))
        new_pts.append(tuple(p2))
    
    if is_closed:
        new_pts.append(new_pts[0])
        
    return new_pts
