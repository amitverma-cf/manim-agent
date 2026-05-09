from dataclasses import dataclass
from typing import Dict, List, Optional

from .models.script_schema import ToolShape


@dataclass(frozen=True)
class PromptProfile:
    family: str
    required_roles: List[str]
    stage: str = "structure"


ROLE_ALIASES = {
    "body": "torso",
    "torso": "torso",
    "chest": "torso",
    "pelvis": "pelvis",
    "head": "head",
    "neck": "neck",
    "ear_l": "ear_left",
    "left_ear": "ear_left",
    "ear_left": "ear_left",
    "ear_r": "ear_right",
    "right_ear": "ear_right",
    "ear_right": "ear_right",
    "eye_l": "eye_left",
    "left_eye": "eye_left",
    "eye_left": "eye_left",
    "eye_r": "eye_right",
    "right_eye": "eye_right",
    "eye_right": "eye_right",
    "nose": "nose",
    "mouth": "mouth",
    "arm_l": "arm_left",
    "left_arm": "arm_left",
    "arm_left": "arm_left",
    "arm_r": "arm_right",
    "right_arm": "arm_right",
    "arm_right": "arm_right",
    "hand_l": "hand_left",
    "left_hand": "hand_left",
    "hand_r": "hand_right",
    "right_hand": "hand_right",
    "leg_l": "leg_left",
    "left_leg": "leg_left",
    "leg_left": "leg_left",
    "leg_r": "leg_right",
    "right_leg": "leg_right",
    "leg_right": "leg_right",
    "foot_l": "foot_left",
    "left_foot": "foot_left",
    "foot_r": "foot_right",
    "right_foot": "foot_right",
    "tail": "tail",
    "roof": "roof",
    "wall": "wall",
    "walls": "wall",
    "door": "door",
    "window": "window",
    "chimney": "chimney",
    "wheel_l": "wheel_left",
    "wheel_r": "wheel_right",
    "wheel": "wheel",
}


STRUCTURAL_CHARACTER_ROLES = {
    "torso",
    "pelvis",
    "neck",
    "head",
    "ear_left",
    "ear_right",
    "arm_left",
    "arm_right",
    "hand_left",
    "hand_right",
    "leg_left",
    "leg_right",
    "foot_left",
    "foot_right",
    "tail",
}

FACE_DETAIL_ROLES = {"eye_left", "eye_right", "nose", "mouth"}

ATTACHED_ROLES = STRUCTURAL_CHARACTER_ROLES | {
    "roof",
    "door",
    "chimney",
    "wheel",
    "wheel_left",
    "wheel_right",
}

CONTAINED_ROLES = FACE_DETAIL_ROLES | {"window"}


def classify_prompt(prompt: str) -> PromptProfile:
    text = prompt.lower()
    if any(word in text for word in ["full body", "girl", "boy", "person", "character", "bunny"]):
        roles = ["torso", "head", "arm_left", "arm_right", "leg_left", "leg_right"]
        if "bunny" in text or "rabbit" in text:
            roles.extend(["ear_left", "ear_right"])
        return PromptProfile(family="full_body_character", required_roles=roles)
    if any(word in text for word in ["house", "home", "building", "cottage"]):
        return PromptProfile(family="architecture", required_roles=["wall", "roof", "door"])
    if any(word in text for word in ["car", "bike", "bicycle", "vehicle", "truck"]):
        return PromptProfile(family="vehicle", required_roles=["wheel_left", "wheel_right"])
    if any(word in text for word in ["landscape", "mountain", "ocean", "garden", "forest"]):
        return PromptProfile(family="landscape", required_roles=[])
    return PromptProfile(family="general_icon", required_roles=[])


def infer_role(shape_id: str, prompt: str = "") -> str:
    sid = shape_id.lower().replace("-", "_")
    if sid in ROLE_ALIASES:
        return ROLE_ALIASES[sid]
    for key, role in ROLE_ALIASES.items():
        if key in sid:
            return role
    if "bunny" in prompt.lower() and "ear" in sid:
        return "ear_left" if sid.endswith("_l") or "left" in sid else "ear_right"
    return "detail"


def role_map_for_shapes(shapes: List[ToolShape], prompt: str = "") -> Dict[str, str]:
    return {shape.id: infer_role(shape.id, prompt) for shape in shapes}


def parent_role(shape: ToolShape, roles: Dict[str, str]) -> Optional[str]:
    if not shape.anchor_target:
        return None
    return roles.get(shape.anchor_target)


def is_attached_role(role: str) -> bool:
    return role in ATTACHED_ROLES


def is_contained_role(role: str) -> bool:
    return role in CONTAINED_ROLES
