from typing import List, Literal, Union
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

def apply_boolean_op(target: Union[Polygon, MultiPolygon], op_type: Literal["union", "difference", "intersection"], tools: List[Union[Polygon, MultiPolygon]]) -> Union[Polygon, MultiPolygon]:
    if not tools:
        return target
    
    # Target might be None if it's an Instantiate that failed to find source
    if target is None:
        return None

    # Ensure target is valid before starting
    if not target.is_valid:
        target = target.buffer(0)
    
    # Process tools to ensure they are valid
    valid_tools = []
    for t in tools:
        if t is not None:
            if not t.is_valid:
                t = t.buffer(0)
            valid_tools.append(t)

    try:
        if op_type == "union":
            # Unary union is more robust and efficient
            return unary_union([target] + valid_tools)
        elif op_type == "difference":
            result = target
            for tool in valid_tools:
                try:
                    result = result.difference(tool)
                except Exception:
                    # If difference fails, try cleaning up both
                    result = result.buffer(0).difference(tool.buffer(0))
                if not result.is_valid:
                    result = result.buffer(0)
            return result
        elif op_type == "intersection":
            result = target
            for tool in valid_tools:
                try:
                    result = result.intersection(tool)
                except Exception:
                    result = result.buffer(0).intersection(tool.buffer(0))
                if not result.is_valid:
                    result = result.buffer(0)
            return result
        else:
            raise ValueError(f"Unknown boolean op: {op_type}")
    except Exception as e:
        # Final fallback: return the original target if everything fails
        # but try to make it valid first
        print(f"Engine Warning: Boolean op '{op_type}' failed ({e}). Returning target.")
        return target.buffer(0)
