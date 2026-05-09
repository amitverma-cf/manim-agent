from typing import List, Literal
from shapely.geometry import Polygon
from shapely.ops import unary_union

def apply_boolean_op(target: Polygon, op_type: Literal["union", "difference", "intersection"], tools: List[Polygon]) -> Polygon:
    if not tools:
        return target
    
    # Target might be None if it's an Instantiate that failed to find source
    if target is None:
        return None

    if op_type == "union":
        # Unary union is more robust and efficient
        return unary_union([target] + tools)
    elif op_type == "difference":
        result = target
        for tool in tools:
            if tool is not None:
                result = result.difference(tool)
        return result
    elif op_type == "intersection":
        result = target
        for tool in tools:
            if tool is not None:
                result = result.intersection(tool)
        return result
    else:
        raise ValueError(f"Unknown boolean op: {op_type}")
