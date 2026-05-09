from typing import List

from .models.script_schema import CSGScript, ToolShape
from .semantics import classify_prompt


def build_seed_script(prompt: str) -> CSGScript:
    profile = classify_prompt(prompt)
    text = prompt.lower()
    if "logo" in text or "space" in text or "tech" in text:
        return _space_logo_seed()
    if profile.family == "architecture" or "villa" in text or "beach" in text:
        return _beach_villa_seed()
    if profile.family == "full_body_character":
        return _character_seed("bunny" in text or "rabbit" in text)
    return _general_icon_seed()


def ensure_composite_baseline(script: CSGScript, prompt: str) -> CSGScript:
    has_boolean = any(
        s.bool_target_op != "none" or s.bool_op_1 != "none" or s.bool_op_2 != "none"
        for s in script.shapes
    )
    has_many_parts = len(script.shapes) >= 8
    if has_boolean or has_many_parts:
        return script

    seed = build_seed_script(prompt)
    return CSGScript(
        cycle_summary=f"{script.cycle_summary} Composite CSG seed added because the submitted script was too primitive.",
        shapes=seed.shapes,
    )


def _space_logo_seed() -> CSGScript:
    shapes: List[ToolShape] = [
        ToolShape(id="logo_disc", type="circle", radius=185, offset_x=500, offset_y=500, fill="#0B1026", stroke="#65E4FF", stroke_width=5),
        ToolShape(id="logo_inner_cut", type="circle", radius=126, offset_x=500, offset_y=500, fill="#000000", bool_target="logo_disc", bool_target_op="difference"),
        ToolShape(id="core_planet", type="circle", radius=74, offset_x=500, offset_y=500, fill="#33D6FF", stroke="#E9FBFF", stroke_width=3),
        ToolShape(id="planet_shadow_cut", type="circle", radius=66, offset_x=530, offset_y=475, fill="#000000", bool_target="core_planet", bool_target_op="difference"),
        ToolShape(id="orbit_band", type="capsule", width=390, height=34, offset_x=500, offset_y=500, rotation=-24, fill="#B6F3FF", opacity=0.88),
        ToolShape(id="orbit_hole", type="capsule", width=310, height=18, offset_x=500, offset_y=500, rotation=-24, fill="#000000", bool_target="orbit_band", bool_target_op="difference"),
        ToolShape(id="rocket_body", type="capsule", width=46, height=128, offset_x=600, offset_y=390, rotation=35, fill="#F5F7FF", stroke="#4F5DFF", stroke_width=3),
        ToolShape(id="rocket_window_cut", type="circle", radius=13, anchor_target="rocket_body", anchor_point="center", child_anchor="center", offset_y=-20, fill="#000000", bool_target="rocket_body", bool_target_op="difference"),
        ToolShape(id="rocket_flame", type="polygon", points=[[-22, 0], [0, 62], [22, 0]], anchor_target="rocket_body", anchor_point="s", child_anchor="n", offset_y=-4, fill="#FFB000"),
        ToolShape(id="star_n", type="polygon", points=[[0, -30], [8, -8], [30, 0], [8, 8], [0, 30], [-8, 8], [-30, 0], [-8, -8]], offset_x=388, offset_y=348, fill="#FFFFFF"),
        ToolShape(id="star_s", type="polygon", points=[[0, -22], [6, -6], [22, 0], [6, 6], [0, 22], [-6, 6], [-22, 0], [-6, -6]], offset_x=642, offset_y=635, fill="#FFFFFF"),
    ]
    return CSGScript(cycle_summary="Seed a composite futuristic space tech logo using rings, subtractive holes, orbit bands, rocket details, and stars.", shapes=shapes)


def _beach_villa_seed() -> CSGScript:
    shapes: List[ToolShape] = [
        ToolShape(id="sky", type="rectangle", width=1000, height=380, offset_x=500, offset_y=190, fill="#BFEAFF"),
        ToolShape(id="mountain_back", type="polygon", points=[[-190, 170], [0, -110], [190, 170]], offset_x=190, offset_y=210, fill="#8CBAD6"),
        ToolShape(id="mountain_mid", type="polygon", points=[[-310, 185], [0, -165], [310, 185]], offset_x=520, offset_y=205, fill="#6D9FBE"),
        ToolShape(id="snow_mid", type="polygon", points=[[-70, -92], [0, -165], [78, -88], [38, -102], [8, -62], [-20, -104]], offset_x=520, offset_y=205, fill="#FFFFFF"),
        ToolShape(id="ocean", type="rectangle", width=1000, height=260, offset_x=500, offset_y=470, fill="#36B6C9"),
        ToolShape(id="shore_cut", type="circle", radius=340, offset_x=210, offset_y=680, fill="#000000", bool_target="ocean", bool_target_op="difference"),
        ToolShape(id="beach", type="rectangle", width=1000, height=360, offset_x=500, offset_y=820, fill="#F7D98B"),
        ToolShape(id="villa_wall", type="rectangle", width=250, height=165, offset_x=650, offset_y=610, fill="#FFF3D7", stroke="#7A4D2B", stroke_width=3),
        ToolShape(id="villa_roof", type="polygon", points=[[-155, 0], [0, -95], [155, 0]], anchor_target="villa_wall", anchor_point="n", child_anchor="s", fill="#C95837"),
        ToolShape(id="door_cut", type="rectangle", width=54, height=92, anchor_target="villa_wall", anchor_point="s", child_anchor="s", offset_y=0, fill="#000000", bool_target="villa_wall", bool_target_op="difference"),
        ToolShape(id="window_l_cut", type="rectangle", width=48, height=48, anchor_target="villa_wall", anchor_point="center", child_anchor="center", offset_x=-70, offset_y=-25, fill="#000000", bool_target="villa_wall", bool_target_op="difference"),
        ToolShape(id="window_r_cut", type="rectangle", width=48, height=48, anchor_target="villa_wall", anchor_point="center", child_anchor="center", offset_x=70, offset_y=-25, fill="#000000", bool_target="villa_wall", bool_target_op="difference"),
        ToolShape(id="garden_bed", type="capsule", width=280, height=90, offset_x=360, offset_y=695, fill="#2E9F55"),
        ToolShape(id="palm_trunk", type="rectangle", width=28, height=150, offset_x=250, offset_y=620, rotation=-8, fill="#8B5A2B"),
        ToolShape(id="palm_leaf_cluster", type="circle", radius=62, anchor_target="palm_trunk", anchor_point="n", child_anchor="center", fill="#2FAD5B"),
        ToolShape(id="palm_leaf_cut", type="circle", radius=48, anchor_target="palm_leaf_cluster", anchor_point="center", child_anchor="center", offset_x=34, offset_y=28, fill="#000000", bool_target="palm_leaf_cluster", bool_target_op="difference"),
    ]
    return CSGScript(cycle_summary="Seed a composite beach villa scene with layered mountains, carved ocean shore, villa cutouts, garden, and palm.", shapes=shapes)


def _character_seed(bunny: bool) -> CSGScript:
    shapes = [
        ToolShape(id="body", type="capsule", width=120, height=190, offset_x=500, offset_y=600, fill="#F5D7C1"),
        ToolShape(id="head", type="circle", radius=78, anchor_target="body", anchor_point="n", child_anchor="s", fill="#F5D7C1"),
        ToolShape(id="arm_l", type="capsule", width=42, height=135, anchor_target="body", anchor_point="w", child_anchor="n", offset_y=-25, fill="#F5D7C1"),
        ToolShape(id="arm_r", type="capsule", width=42, height=135, anchor_target="body", anchor_point="e", child_anchor="n", offset_y=-25, fill="#F5D7C1"),
        ToolShape(id="leg_l", type="capsule", width=48, height=155, anchor_target="body", anchor_point="sw", child_anchor="n", offset_x=24, fill="#F5D7C1"),
        ToolShape(id="leg_r", type="capsule", width=48, height=155, anchor_target="body", anchor_point="se", child_anchor="n", offset_x=-24, fill="#F5D7C1"),
    ]
    if bunny:
        shapes.extend([
            ToolShape(id="ear_l", type="capsule", width=34, height=145, anchor_target="head", anchor_point="nw", child_anchor="s", offset_x=22, fill="#F5D7C1"),
            ToolShape(id="ear_r", type="capsule", width=34, height=145, anchor_target="head", anchor_point="ne", child_anchor="s", offset_x=-22, fill="#F5D7C1"),
        ])
    return CSGScript(cycle_summary="Seed a connected full-body character scaffold.", shapes=shapes)


def _general_icon_seed() -> CSGScript:
    return CSGScript(cycle_summary="Seed a simple composite icon.", shapes=[
        ToolShape(id="badge", type="circle", radius=180, offset_x=500, offset_y=500, fill="#1D3557"),
        ToolShape(id="badge_hole", type="circle", radius=120, offset_x=500, offset_y=500, fill="#000000", bool_target="badge", bool_target_op="difference"),
        ToolShape(id="mark", type="polygon", points=[[0, -90], [80, 70], [-80, 70]], offset_x=500, offset_y=500, fill="#F1FAEE"),
    ])
