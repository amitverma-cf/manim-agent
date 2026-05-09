from typing import Any, Dict, List, Tuple

from ..models.script_schema import CSGScript, ToolShape
from ..semantics import classify_prompt, infer_role


DEFAULT_SENTINELS: Dict[str, Any] = {
    "radius": 100.0,
    "width": 200.0,
    "height": 100.0,
    "points": [[0, 0], [100, 0], [100, 100]],
}


ROLE_DEFAULTS: Dict[str, Dict[str, float]] = {
    "torso": {"type": "capsule", "width": 170.0, "height": 230.0},
    "pelvis": {"type": "capsule", "width": 150.0, "height": 90.0},
    "head": {"type": "circle", "radius": 75.0},
    "neck": {"type": "rectangle", "width": 34.0, "height": 36.0},
    "ear_left": {"type": "capsule", "width": 34.0, "height": 145.0},
    "ear_right": {"type": "capsule", "width": 34.0, "height": 145.0},
    "eye_left": {"type": "circle", "radius": 10.0},
    "eye_right": {"type": "circle", "radius": 10.0},
    "nose": {"type": "circle", "radius": 8.0},
    "mouth": {"type": "capsule", "width": 32.0, "height": 10.0},
    "arm_left": {"type": "capsule", "width": 48.0, "height": 150.0},
    "arm_right": {"type": "capsule", "width": 48.0, "height": 150.0},
    "hand_left": {"type": "circle", "radius": 22.0},
    "hand_right": {"type": "circle", "radius": 22.0},
    "leg_left": {"type": "capsule", "width": 54.0, "height": 185.0},
    "leg_right": {"type": "capsule", "width": 54.0, "height": 185.0},
    "foot_left": {"type": "capsule", "width": 78.0, "height": 34.0},
    "foot_right": {"type": "capsule", "width": 78.0, "height": 34.0},
    "tail": {"type": "circle", "radius": 28.0},
    "roof": {"type": "polygon"},
    "wall": {"type": "rectangle", "width": 320.0, "height": 240.0},
    "door": {"type": "rectangle", "width": 70.0, "height": 120.0},
    "window": {"type": "rectangle", "width": 70.0, "height": 70.0},
    "chimney": {"type": "rectangle", "width": 46.0, "height": 90.0},
    "wheel": {"type": "circle", "radius": 42.0},
    "wheel_left": {"type": "circle", "radius": 42.0},
    "wheel_right": {"type": "circle", "radius": 42.0},
}


def normalize_script(script: CSGScript, prompt: str = "") -> Tuple[CSGScript, List[Dict[str, str]]]:
    normalized_shapes: List[ToolShape] = []
    messages: List[Dict[str, str]] = []
    profile = classify_prompt(prompt)

    for shape in script.shapes:
        updated = shape.model_copy(deep=True)
        role = infer_role(updated.id, prompt)
        _normalize_shape_dimensions(updated, role, messages)
        _normalize_character_relationship(updated, role, profile.family, messages)
        normalized_shapes.append(updated)

    if profile.family == "full_body_character":
        _repair_full_body_character(normalized_shapes, prompt, messages)

    normalized = CSGScript(cycle_summary=script.cycle_summary, shapes=normalized_shapes)
    return normalized, messages


def _field_was_default(shape: ToolShape, field_name: str) -> bool:
    return field_name not in shape.model_fields_set and getattr(shape, field_name) == DEFAULT_SENTINELS.get(field_name)


def _normalize_shape_dimensions(shape: ToolShape, role: str, messages: List[Dict[str, str]]) -> None:
    role_defaults = ROLE_DEFAULTS.get(role, {})
    preferred_type = role_defaults.get("type")
    if preferred_type and shape.type != preferred_type and role in {
        "head",
        "ear_left",
        "ear_right",
        "arm_left",
        "arm_right",
        "leg_left",
        "leg_right",
        "tail",
        "eye_left",
        "eye_right",
        "nose",
        "mouth",
    }:
        old_type = shape.type
        shape.type = preferred_type
        messages.append(_msg(shape.id, "Schema", f"Role '{role}' coerced from {old_type} to {preferred_type}."))

    if shape.type == "circle":
        if "radius" in role_defaults and (_field_was_default(shape, "radius") or role in {"head", "eye_left", "eye_right", "nose", "tail"}):
            old = shape.radius
            shape.radius = role_defaults["radius"]
            messages.append(_msg(shape.id, "Schema", f"Circle radius default {old} replaced with role-aware {shape.radius}."))
        return

    if shape.type in {"rectangle", "capsule"}:
        width_defaulted = _field_was_default(shape, "width")
        height_defaulted = _field_was_default(shape, "height")
        if (width_defaulted or role in {"ear_left", "ear_right", "arm_left", "arm_right", "leg_left", "leg_right", "mouth"}) and "width" in role_defaults:
            old = shape.width
            shape.width = role_defaults["width"]
            messages.append(_msg(shape.id, "Schema", f"{shape.type} width default {old} replaced with role-aware {shape.width}."))
        if (height_defaulted or role in {"ear_left", "ear_right", "arm_left", "arm_right", "leg_left", "leg_right", "mouth"}) and "height" in role_defaults:
            old = shape.height
            shape.height = role_defaults["height"]
            messages.append(_msg(shape.id, "Schema", f"{shape.type} height default {old} replaced with role-aware {shape.height}."))

        if role in {"ear_left", "ear_right", "arm_left", "arm_right", "leg_left", "leg_right"} and shape.width >= shape.height:
            old_w, old_h = shape.width, shape.height
            shape.width = min(old_w, old_h) * 0.55
            shape.height = max(old_w, old_h) * 1.35
            messages.append(_msg(shape.id, "Orientation", f"{role} capsule made vertical: {old_w}x{old_h} -> {shape.width:.1f}x{shape.height:.1f}."))
        return

    if shape.type == "polygon":
        if _field_was_default(shape, "points"):
            messages.append(_msg(shape.id, "Schema", "Polygon uses default triangle points; planner should provide explicit points."))
        return

    if shape.type == "instantiate" and not shape.source:
        messages.append(_msg(shape.id, "Schema", "Instantiate shape has no source id."))


def _normalize_character_relationship(shape: ToolShape, role: str, family: str, messages: List[Dict[str, str]]) -> None:
    if family != "full_body_character":
        return
    if not shape.anchor_target:
        return

    attached_roles = {"head", "ear_left", "ear_right", "arm_left", "arm_right", "leg_left", "leg_right", "tail"}
    contained_roles = {"eye_left", "eye_right", "nose", "mouth"}

    if role in attached_roles:
        max_reasonable = max(shape.width, shape.height, shape.radius) * 0.75
        if abs(shape.offset_x) > max_reasonable or abs(shape.offset_y) > max_reasonable:
            messages.append(_msg(shape.id, "Relationship-Gap", f"Large child offset ({shape.offset_x}, {shape.offset_y}) is suspicious for attached role {role}."))

    if role in contained_roles:
        max_reasonable = 90.0
        if abs(shape.offset_x) > max_reasonable or abs(shape.offset_y) > max_reasonable:
            messages.append(_msg(shape.id, "Containment", f"Face detail offset ({shape.offset_x}, {shape.offset_y}) is suspicious for containment inside the head."))


def _msg(shape_id: str, msg_type: str, text: str) -> Dict[str, str]:
    return {"id": shape_id, "type": msg_type, "message": text}


def _repair_full_body_character(shapes: List[ToolShape], prompt: str, messages: List[Dict[str, str]]) -> None:
    role_to_shape = {infer_role(shape.id, prompt): shape for shape in shapes}
    bunny = "bunny" in prompt.lower() or "rabbit" in prompt.lower()

    torso = role_to_shape.get("torso")
    if torso is None:
        torso = ToolShape(id="torso", type="capsule", width=170, height=230, offset_x=500, offset_y=520, fill="#F5D7C1")
        shapes.insert(0, torso)
        role_to_shape["torso"] = torso
        messages.append(_msg("torso", "Missing-Role", "Inserted required torso for full-body character."))

    if not torso.anchor_target:
        if torso.offset_x < 250 or torso.offset_x > 750:
            old = torso.offset_x
            torso.offset_x = 500.0
            messages.append(_msg(torso.id, "Bounds", f"Torso root x moved from {old} to 500."))
        if torso.offset_y < 430 or torso.offset_y > 650:
            old = torso.offset_y
            torso.offset_y = 520.0
            messages.append(_msg(torso.id, "Bounds", f"Torso root y moved from {old} to 520 to leave room for head and ears."))

    head = _ensure_shape(shapes, role_to_shape, "head", ToolShape(
        id="head", type="circle", radius=75, anchor_target=torso.id,
        anchor_point="n", child_anchor="s", fill=torso.fill
    ), messages)
    _force_circle(head, "head", messages)
    _snap(head, torso.id, "n", "s", 0.0, 0.0, messages)

    if bunny:
        ear_l = _ensure_shape(shapes, role_to_shape, "ear_left", ToolShape(
            id="ear_l", type="capsule", width=34, height=145, anchor_target=head.id,
            anchor_point="nw", child_anchor="s", offset_x=22, offset_y=0, fill=head.fill
        ), messages)
        ear_r = _ensure_shape(shapes, role_to_shape, "ear_right", ToolShape(
            id="ear_r", type="capsule", width=34, height=145, anchor_target=head.id,
            anchor_point="ne", child_anchor="s", offset_x=-22, offset_y=0, fill=head.fill
        ), messages)
        _force_capsule(ear_l, "ear_left", messages)
        _force_capsule(ear_r, "ear_right", messages)
        _snap(ear_l, head.id, "nw", "s", 22.0, 0.0, messages)
        _snap(ear_r, head.id, "ne", "s", -22.0, 0.0, messages)

    arm_l = _ensure_shape(shapes, role_to_shape, "arm_left", ToolShape(
        id="arm_l", type="capsule", width=48, height=150, anchor_target=torso.id,
        anchor_point="w", child_anchor="n", offset_y=-35, fill=torso.fill
    ), messages)
    arm_r = _ensure_shape(shapes, role_to_shape, "arm_right", ToolShape(
        id="arm_r", type="capsule", width=48, height=150, anchor_target=torso.id,
        anchor_point="e", child_anchor="n", offset_y=-35, fill=torso.fill
    ), messages)
    leg_l = _ensure_shape(shapes, role_to_shape, "leg_left", ToolShape(
        id="leg_l", type="capsule", width=54, height=185, anchor_target=torso.id,
        anchor_point="sw", child_anchor="n", offset_x=25, fill=torso.fill
    ), messages)
    leg_r = _ensure_shape(shapes, role_to_shape, "leg_right", ToolShape(
        id="leg_r", type="capsule", width=54, height=185, anchor_target=torso.id,
        anchor_point="se", child_anchor="n", offset_x=-25, fill=torso.fill
    ), messages)
    for shape, role in [(arm_l, "arm_left"), (arm_r, "arm_right"), (leg_l, "leg_left"), (leg_r, "leg_right")]:
        _force_capsule(shape, role, messages)

    _snap(arm_l, torso.id, "w", "n", 0.0, -35.0, messages)
    _snap(arm_r, torso.id, "e", "n", 0.0, -35.0, messages)
    _snap(leg_l, torso.id, "sw", "n", 25.0, 0.0, messages)
    _snap(leg_r, torso.id, "se", "n", -25.0, 0.0, messages)

    if bunny:
        tail = _ensure_shape(shapes, role_to_shape, "tail", ToolShape(
            id="tail", type="circle", radius=28, anchor_target=torso.id,
            anchor_point="e", child_anchor="w", offset_x=8, offset_y=35, fill=torso.fill
        ), messages)
        _force_circle(tail, "tail", messages)
        _snap(tail, torso.id, "e", "w", 8.0, 35.0, messages)

    _ensure_face_detail(shapes, role_to_shape, "eye_left", "eye_l", head.id, -28, -18, "#111111", messages)
    _ensure_face_detail(shapes, role_to_shape, "eye_right", "eye_r", head.id, 28, -18, "#111111", messages)
    _ensure_face_detail(shapes, role_to_shape, "nose", "nose", head.id, 0, 14, "#D98B8B", messages)
    mouth = _ensure_shape(shapes, role_to_shape, "mouth", ToolShape(
        id="mouth", type="capsule", width=32, height=10, anchor_target=head.id,
        anchor_point="center", child_anchor="center", offset_x=0, offset_y=36, fill="#9B4D4D"
    ), messages)
    _force_capsule(mouth, "mouth", messages)
    _snap(mouth, head.id, "center", "center", 0.0, 36.0, messages)


def _ensure_face_detail(
    shapes: List[ToolShape],
    role_to_shape: Dict[str, ToolShape],
    role: str,
    shape_id: str,
    parent_id: str,
    offset_x: float,
    offset_y: float,
    fill: str,
    messages: List[Dict[str, str]],
) -> ToolShape:
    shape = _ensure_shape(shapes, role_to_shape, role, ToolShape(
        id=shape_id, type="circle", radius=ROLE_DEFAULTS[role]["radius"],
        anchor_target=parent_id, anchor_point="center", child_anchor="center",
        offset_x=offset_x, offset_y=offset_y, fill=fill
    ), messages)
    _force_circle(shape, role, messages)
    _snap(shape, parent_id, "center", "center", offset_x, offset_y, messages)
    return shape


def _ensure_shape(
    shapes: List[ToolShape],
    role_to_shape: Dict[str, ToolShape],
    role: str,
    default_shape: ToolShape,
    messages: List[Dict[str, str]],
) -> ToolShape:
    existing = role_to_shape.get(role)
    if existing is not None:
        return existing
    shapes.append(default_shape)
    role_to_shape[role] = default_shape
    messages.append(_msg(default_shape.id, "Missing-Role", f"Inserted missing role '{role}'."))
    return default_shape


def _force_circle(shape: ToolShape, role: str, messages: List[Dict[str, str]]) -> None:
    if shape.type != "circle":
        old = shape.type
        shape.type = "circle"
        messages.append(_msg(shape.id, "Schema", f"Role '{role}' coerced from {old} to circle."))
    if "radius" in ROLE_DEFAULTS.get(role, {}):
        shape.radius = ROLE_DEFAULTS[role]["radius"]


def _force_capsule(shape: ToolShape, role: str, messages: List[Dict[str, str]]) -> None:
    if shape.type != "capsule":
        old = shape.type
        shape.type = "capsule"
        messages.append(_msg(shape.id, "Schema", f"Role '{role}' coerced from {old} to capsule."))
    defaults = ROLE_DEFAULTS.get(role, {})
    if "width" in defaults:
        shape.width = defaults["width"]
    if "height" in defaults:
        shape.height = defaults["height"]


def _snap(
    shape: ToolShape,
    parent_id: str,
    anchor_point: str,
    child_anchor: str,
    offset_x: float,
    offset_y: float,
    messages: List[Dict[str, str]],
) -> None:
    old = (shape.anchor_target, shape.anchor_point, shape.child_anchor, shape.offset_x, shape.offset_y)
    new = (parent_id, anchor_point, child_anchor, offset_x, offset_y)
    if old != new:
        shape.anchor_target = parent_id
        shape.anchor_point = anchor_point
        shape.child_anchor = child_anchor
        shape.offset_x = offset_x
        shape.offset_y = offset_y
        messages.append(_msg(shape.id, "Relationship-Gap", f"Snapped relation from {old} to {new}."))
