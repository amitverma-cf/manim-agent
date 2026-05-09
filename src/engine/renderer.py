from typing import Dict, List
from shapely.geometry import Polygon
from .resolver import ResolvedShape

def render_scene(resolved_shapes: Dict[str, ResolvedShape], output_svg_path: str, output_png_path: str):
    # Attempt to add Cairo DLL to PATH if on Windows and local cairo exists
    import os
    import sys
    from pathlib import Path
    if sys.platform == "win32":
        # Look for cairo in project root
        project_root = Path(__file__).parent.parent.parent
        cairo_search = list(project_root.glob("cairo/*/lib/x64/cairo.dll"))
        if cairo_search:
            cairo_dir = cairo_search[0].parent
            os.environ["PATH"] = str(cairo_dir) + os.pathsep + os.environ["PATH"]
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(str(cairo_dir))
                except Exception:
                    pass

    svg_header = '<svg width="1000" height="1000" viewBox="0 0 1000 1000" xmlns="http://www.w3.org/2000/svg">'
    svg_footer = '</svg>'
    
    paths = []
    # Plan says: "Standard CSG" - usually we render shapes in order or by visibility
    for sid, res in resolved_shapes.items():
        if not res.is_visible or res.world_geometry is None:
            continue
            
        style = res.shape_def.style
        fill = style.fill or "none"
        stroke = style.stroke or "none"
        stroke_width = style.stroke_width or 0
        opacity = style.opacity or 1.0
        
        # Convert shapely polygon to SVG path data
        geoms = [res.world_geometry] if res.world_geometry.geom_type == 'Polygon' else list(res.world_geometry.geoms)
        
        path_data_parts = []
        for geom in geoms:
            # Exterior
            coords = list(geom.exterior.coords)
            if not coords: continue
            
            p_data = f"M {coords[0][0]} {coords[0][1]} "
            for p in coords[1:]:
                p_data += f"L {p[0]} {p[1]} "
            p_data += "Z "
            
            # Interiors (Holes)
            for interior in geom.interiors:
                icoords = list(interior.coords)
                p_data += f"M {icoords[0][0]} {icoords[0][1]} "
                for p in icoords[1:]:
                    p_data += f"L {p[0]} {p[1]} "
                p_data += "Z "
            path_data_parts.append(p_data)

        full_path_data = " ".join(path_data_parts)
        path_tag = f'<path d="{full_path_data}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" fill-opacity="{opacity}" stroke-opacity="{opacity}" />'
        paths.append(path_tag)
        
    svg_content = svg_header + "\n" + "\n".join(paths) + "\n" + svg_footer
    
    with open(output_svg_path, "w") as f:
        f.write(svg_content)
        
    # Export to PNG (Optional)
    try:
        import cairosvg
        cairosvg.svg2png(bytestring=svg_content.encode('utf-8'), write_to=output_png_path)
    except Exception as e1:
        try:
            from svglib.svglib import svg2rlg
            from reportlab.graphics import renderPM
            drawing = svg2rlg(output_svg_path)
            renderPM.drawToFile(drawing, output_png_path, fmt="PNG")
        except Exception as e2:
            print(f"Warning: PNG export failed. CairoSVG: {e1}, Svglib: {e2}")
