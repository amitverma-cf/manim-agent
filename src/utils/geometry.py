import math
import numpy as np
from typing import List, Tuple, Union, Optional

def get_rotation_matrix(degrees: float) -> np.ndarray:
    radians = math.radians(degrees)
    c, s = math.cos(radians), math.sin(radians)
    return np.array([[c, -s], [s, c]])

def normalize_color(color: Optional[str]) -> str:
    if not color:
        return "none"
    if color.startswith("#"):
        return color.upper()
    # Basic named color to hex conversion could go here, 
    # but for now we assume hex or none.
    return color

def resolve_polar(angle_deg: float, distance: float) -> Tuple[float, float]:
    # angle is clockwise from 12 o'clock
    # 0 deg -> (0, -1) if Y is down? 
    # Usually in SVG/Graphics, Y is down.
    # 12 o'clock is (0, -distance)
    # 3 o'clock is (distance, 0)
    # 6 o'clock is (0, distance)
    # 9 o'clock is (-distance, 0)
    radians = math.radians(angle_deg)
    dx = distance * math.sin(radians)
    dy = -distance * math.cos(radians)
    return dx, dy

def get_anchor_point_local(bbox: Tuple[float, float, float, float], point_name: str) -> Tuple[float, float]:
    minx, miny, maxx, maxy = bbox
    midx = (minx + maxx) / 2
    midy = (miny + maxy) / 2

    mapping = {
        "center": (midx, midy),
        "n": (midx, miny),
        "s": (midx, maxy),
        "e": (maxx, midy),
        "w": (minx, midy),
        "ne": (maxx, miny),
        "nw": (minx, miny),
        "se": (maxx, maxy),
        "sw": (minx, maxy)
    }
    return mapping.get(point_name, (midx, midy))

def get_geometry_complexity(geom) -> int:
    """Calculates total vertex count for a Shapely geometry (Polygon or MultiPolygon)."""
    if geom is None:
        return 0
    if hasattr(geom, "geom_type"):
        if geom.geom_type == 'Polygon':
            count = len(geom.exterior.coords)
            for interior in geom.interiors:
                count += len(interior.coords)
            return count
        elif geom.geom_type == 'MultiPolygon':
            return sum(get_geometry_complexity(g) for g in geom.geoms)
    return 0

