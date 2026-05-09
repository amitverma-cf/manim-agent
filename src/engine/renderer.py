from typing import Dict

from .reporting import anchor_world_point
from .resolver import ResolvedShape


def render_scene(resolved_shapes: Dict[str, ResolvedShape], output_svg_path: str, output_png_path: str):
    _ensure_cairo_path()
    svg_content = build_svg_content(resolved_shapes)
    with open(output_svg_path, "w") as f:
        f.write(svg_content)
    _export_png(svg_content, output_svg_path, output_png_path)


def render_debug_scene(resolved_shapes: Dict[str, ResolvedShape], output_svg_path: str, output_png_path: str):
    _ensure_cairo_path()
    svg_content = build_svg_content(resolved_shapes).replace("</svg>", _build_debug_overlay(resolved_shapes) + "\n</svg>")
    with open(output_svg_path, "w") as f:
        f.write(svg_content)
    _export_png(svg_content, output_svg_path, output_png_path)


def build_svg_content(resolved_shapes: Dict[str, ResolvedShape]) -> str:
    svg_header = '<svg width="1000" height="1000" viewBox="0 0 1000 1000" xmlns="http://www.w3.org/2000/svg">'
    svg_footer = '</svg>'

    paths = []
    for sid, res in resolved_shapes.items():
        if not res.is_visible or res.world_geometry is None:
            continue

        geom = res.world_geometry
        if geom.is_empty:
            print(f"Engine Debug: Shape '{sid}' is empty. Skipping path.")
            continue

        print(f"Engine Debug: Rendering '{sid}' ({geom.geom_type}, area={geom.area:.1f})")

        style = res.shape_def.style
        fill = style.fill or "none"
        stroke = style.stroke or "none"
        stroke_width = style.stroke_width or 0
        opacity = style.opacity or 1.0

        if geom.geom_type == 'Polygon':
            geoms = [geom]
        elif geom.geom_type == 'MultiPolygon':
            geoms = list(geom.geoms)
        elif geom.geom_type == 'GeometryCollection':
            geoms = [g for g in geom.geoms if g.geom_type in ['Polygon', 'MultiPolygon']]
            flat_geoms = []
            for g in geoms:
                if g.geom_type == 'Polygon':
                    flat_geoms.append(g)
                else:
                    flat_geoms.extend(list(g.geoms))
            geoms = flat_geoms
        else:
            continue

        path_data_parts = []
        for g in geoms:
            if g.is_empty or not hasattr(g, 'exterior') or g.exterior is None:
                continue

            coords = list(g.exterior.coords)
            if not coords:
                continue

            p_data = f"M {coords[0][0]:.2f} {coords[0][1]:.2f} "
            for p in coords[1:]:
                p_data += f"L {p[0]:.2f} {p[1]:.2f} "
            p_data += "Z "

            for interior in g.interiors:
                icoords = list(interior.coords)
                if not icoords:
                    continue
                p_data += f"M {icoords[0][0]:.2f} {icoords[0][1]:.2f} "
                for p in icoords[1:]:
                    p_data += f"L {p[0]:.2f} {p[1]:.2f} "
                p_data += "Z "
            path_data_parts.append(p_data)

        if not path_data_parts:
            continue

        full_path_data = " ".join(path_data_parts)
        safe_id = _safe_xml_id(sid)
        path_tag = (
            f'<path id="{safe_id}" data-shape-id="{sid}" d="{full_path_data}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" '
            f'fill-opacity="{opacity}" stroke-opacity="{opacity}" />'
        )
        paths.append(path_tag)

    return svg_header + "\n" + "\n".join(paths) + "\n" + svg_footer


def _build_debug_overlay(resolved_shapes: Dict[str, ResolvedShape]) -> str:
    elements = ['<g id="debug_overlay" font-family="Arial, sans-serif" font-size="13" fill="none">']
    colors = ["#E63946", "#2A9D8F", "#457B9D", "#F4A261", "#7B2CBF", "#2D6A4F"]

    for idx, (sid, res) in enumerate(resolved_shapes.items()):
        if not res.is_visible or res.world_geometry is None or res.world_geometry.is_empty:
            continue

        minx, miny, maxx, maxy = res.world_geometry.bounds
        color = colors[idx % len(colors)]
        elements.append(
            f'<rect x="{minx:.2f}" y="{miny:.2f}" width="{maxx-minx:.2f}" height="{maxy-miny:.2f}" '
            f'stroke="{color}" stroke-width="2" fill="none" stroke-dasharray="6 4" />'
        )
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        elements.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="4" fill="{color}" stroke="none" />')
        elements.append(f'<text x="{minx:.2f}" y="{max(14, miny - 5):.2f}" fill="{color}" stroke="none">{sid}</text>')

        anchor = res.shape_def.anchor
        if anchor and anchor.target and anchor.target in resolved_shapes:
            parent = resolved_shapes[anchor.target]
            px, py = anchor_world_point(parent, anchor.point)
            cx2, cy2 = anchor_world_point(res, anchor.child_point)
            elements.append(f'<line x1="{px:.2f}" y1="{py:.2f}" x2="{cx2:.2f}" y2="{cy2:.2f}" stroke="{color}" stroke-width="2" />')
            elements.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="#FFFFFF" stroke="{color}" stroke-width="2" />')
            elements.append(f'<circle cx="{cx2:.2f}" cy="{cy2:.2f}" r="5" fill="{color}" stroke="#FFFFFF" stroke-width="1" />')

    elements.append("</g>")
    return "\n".join(elements)


def _export_png(svg_content: str, output_svg_path: str, output_png_path: str):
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


def _safe_xml_id(sid: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in sid)
    return cleaned if cleaned and not cleaned[0].isdigit() else f"shape_{cleaned}"


def _ensure_cairo_path():
    import os
    import sys
    from pathlib import Path

    if sys.platform == "win32":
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
