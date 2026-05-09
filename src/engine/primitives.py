import numpy as np
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from typing import List, Tuple

def create_circle(radius: float, segments: int = 64) -> Polygon:
    return Point(0, 0).buffer(radius, quad_segs=segments//4)

def create_rectangle(width: float, height: float) -> Polygon:
    return box(-width/2, -height/2, width/2, height/2)

def create_capsule(width: float, height: float) -> Polygon:
    # A capsule can be seen as a rectangle with semicircles at the ends.
    # If width > height, semicircles are at the left and right.
    # If height > width, semicircles are at the top and bottom.
    if width >= height:
        radius = height / 2
        rect_w = width - height
        rect = box(-rect_w/2, -radius, rect_w/2, radius)
        left_circle = Point(-rect_w/2, 0).buffer(radius)
        right_circle = Point(rect_w/2, 0).buffer(radius)
        return unary_union([rect, left_circle, right_circle])
    else:
        radius = width / 2
        rect_h = height - width
        rect = box(-radius, -rect_h/2, radius, rect_h/2)
        top_circle = Point(0, -rect_h/2).buffer(radius)
        bottom_circle = Point(0, rect_h/2).buffer(radius)
        return unary_union([rect, top_circle, bottom_circle])

def create_polygon(points: List[List[float]], initial_rotation: float = 0.0) -> Polygon:
    poly = Polygon(points)
    # Apply initial rotation around its centroid or origin? 
    # Plan says: "to orient shapes before relative transforms are applied"
    # Usually we define points relative to (0,0).
    if initial_rotation != 0:
        from shapely.affinity import rotate
        poly = rotate(poly, initial_rotation, origin=(0, 0))
    return poly
