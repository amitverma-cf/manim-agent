import skia
import os
from typing import Dict
from .engine import ResolvedShape

def render_scene(resolved_shapes: Dict[str, ResolvedShape], output_svg_path: str, output_png_path: str):
    # 1. Raster Rendering (PNG)
    surface = skia.Surface(1000, 1000)
    with surface as canvas:
        canvas.clear(skia.ColorWHITE)
        _draw_scene(canvas, resolved_shapes)
    
    image = surface.makeImageSnapshot()
    image.save(output_png_path, skia.kPNG)

    # 2. Vector Rendering (SVG)
    stream = skia.FILEWStream(output_svg_path)
    canvas = skia.SVGCanvas.Make(skia.Rect.MakeWH(1000, 1000), stream)
    if canvas:
        _draw_scene(canvas, resolved_shapes)
        del canvas # Force flush and close of the SVG stream

def render_debug_scene(resolved_shapes: Dict[str, ResolvedShape], output_png_path: str):
    """Renders a version with a 10x10 grid and shape labels for the VLM."""
    surface = skia.Surface(1000, 1000)
    with surface as canvas:
        canvas.clear(skia.ColorWHITE)
        _draw_scene(canvas, resolved_shapes)
        _draw_vlm_overlay(canvas, resolved_shapes)
    
    image = surface.makeImageSnapshot()
    image.save(output_png_path, skia.kPNG)

def _draw_vlm_overlay(canvas: skia.Canvas, resolved_shapes: Dict[str, ResolvedShape]):
    cell_size = 1000 / 10.0
    
    # 1. Draw 10x10 Grid & Blue Labels (Numerical Only)
    grid_paint = skia.Paint(Color=skia.Color(128, 128, 128, 40), Style=skia.Paint.kStroke_Style, StrokeWidth=1)
    grid_text_paint = skia.Paint(Color=skia.ColorBLUE, AntiAlias=True)
    grid_text_paint.setAlpha(100) # Semi-transparent blue for grid labels
    grid_font = skia.Font(skia.Typeface('Arial'), 12)
    
    for i in range(11):
        pos = i * cell_size
        canvas.drawLine(pos, 0, pos, 1000, grid_paint) # Vertical
        canvas.drawLine(0, pos, 1000, pos, grid_paint) # Horizontal

    for row in range(10):
        for col in range(10):
            # Label with ONLY absolute pixel coordinates
            px = int(col * cell_size)
            py = int(row * cell_size)
            label = f"{px}x{py}"
            canvas.drawString(label, col * cell_size + 2, row * cell_size + 14, grid_font, grid_text_paint)

    # 2. Draw Bounding Boxes with Inline Black Metadata
    box_paint = skia.Paint(Color=skia.ColorRED, Style=skia.Paint.kStroke_Style, StrokeWidth=2)
    shape_text_paint = skia.Paint(Color=skia.ColorBLACK, AntiAlias=True)
    shape_font = skia.Font(skia.Typeface('Arial'), 14)
    
    bg_paint = skia.Paint(Color=skia.ColorWHITE)
    bg_paint.setAlpha(180)

    for sid, res in resolved_shapes.items():
        if not res.world_geometry: continue
        if not res.is_visible: continue # Do not draw overlay for invisible/boolean shapes
        
        bounds = res.world_geometry.getBounds()
        canvas.drawRect(bounds, box_paint)
        
        cx, cy = bounds.centerX(), bounds.centerY()
        w, h = bounds.width(), bounds.height()
        
        # Label: ID(cx:Xxcy:YxWxH)
        label_str = f"{sid}(cx:{cx:.0f}xcy:{cy:.0f}x{w:.0f}x{h:.0f})"
        
        # Draw background for text label legibility
        text_width = shape_font.measureText(label_str)
        # Offset metadata slightly downward to avoid grid labels
        label_y = bounds.fTop + 18 if bounds.fTop < 20 else bounds.fTop - 5
        text_rect = skia.Rect.MakeXYWH(bounds.fLeft, label_y - 14, text_width + 4, 18)
        canvas.drawRect(text_rect, bg_paint)
        
        canvas.drawString(label_str, bounds.fLeft + 2, label_y - 4, shape_font, shape_text_paint)

def _draw_scene(canvas: skia.Canvas, resolved_shapes: Dict[str, ResolvedShape]):
    for sid, res in resolved_shapes.items():
        if not res.is_visible or not res.world_geometry:
            continue
            
        opacity = res.shape_def.style.opacity or 1.0
        
        # Fill
        color_hex = res.shape_def.style.fill
        if color_hex and color_hex != "none":
            fill_paint = skia.Paint()
            fill_paint.setAntiAlias(True)
            fill_paint.setStyle(skia.Paint.kFill_Style)
            fill_paint.setColor(_hex_to_skcolor(color_hex, opacity))
            canvas.drawPath(res.world_geometry, fill_paint)
        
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
