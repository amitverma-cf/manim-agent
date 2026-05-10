import skia
import os
from typing import Dict
from .engine import ResolvedShape

def render_scene(resolved_shapes: Dict[str, ResolvedShape], output_svg_path: str, output_png_path: str):
    # 1. Raster Rendering (PNG)
    surface = skia.Surface(1000, 1000)
    with surface as canvas:
        canvas.clear(skia.ColorWHITE) # Default background is handled by 'bg' shape usually, but safety first
        _draw_to_canvas(canvas, resolved_shapes)
    
    image = surface.makeImageSnapshot()
    image.save(output_png_path, skia.kPNG)

    # 2. Vector Rendering (SVG)
    stream = skia.FILEWStream(output_svg_path)
    canvas = skia.SVGCanvas.Make(skia.Rect.MakeWH(1000, 1000), stream)
    _draw_to_canvas(canvas, resolved_shapes)
    del canvas # Flush SVG commands

def _draw_to_canvas(canvas: skia.Canvas, resolved_shapes: Dict[str, ResolvedShape]):
    for sid, res in resolved_shapes.items():
        if not res.is_visible or not res.world_geometry:
            continue
            
        paint = skia.Paint()
        paint.setAntiAlias(True)
        
        # Color & Opacity
        color_hex = res.shape_def.style.fill or "#000000"
        opacity = res.shape_def.style.opacity or 1.0
        sk_color = _hex_to_skcolor(color_hex, opacity)
        
        # Fill
        paint.setStyle(skia.Paint.kFill_Style)
        paint.setColor(sk_color)
        canvas.drawPath(res.world_geometry, paint)
        
        # Stroke
        stroke_hex = res.shape_def.style.stroke
        if stroke_hex and stroke_hex != "none":
            stroke_paint = skia.Paint()
            stroke_paint.setAntiAlias(True)
            stroke_paint.setStyle(skia.Paint.kStroke_Style)
            stroke_paint.setStrokeWidth(res.shape_def.style.stroke_width or 1.0)
            stroke_paint.setColor(_hex_to_skcolor(stroke_hex, opacity))
            canvas.drawPath(res.world_geometry, stroke_paint)

def _hex_to_skcolor(hex_str: str, opacity: float) -> int:
    """Converts #RRGGBB or name to Skia color integer with opacity."""
    hex_str = hex_str.strip().lstrip('#')
    
    # Simple name map for common names if LLM is lazy
    name_map = {"white": "FFFFFF", "black": "000000", "red": "FF0000", "yellow": "FFFF00", "blue": "0000FF"}
    if hex_str.lower() in name_map:
        hex_str = name_map[hex_str.lower()]
        
    if len(hex_str) == 3:
        hex_str = "".join([c*2 for c in hex_str])
        
    try:
        r = int(hex_str[0:2], 16)
        g = int(hex_str[2:4], 16)
        b = int(hex_str[4:6], 16)
        a = int(opacity * 255)
        return skia.Color(r, g, b, a)
    except:
        return skia.ColorBLACK
