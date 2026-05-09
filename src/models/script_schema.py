from typing import List, Optional, Union, Literal, Dict
from pydantic import BaseModel, Field

class OffsetCartesian(BaseModel):
    x: float = 0.0
    y: float = 0.0

class OffsetPolar(BaseModel):
    angle: float  # Degrees clockwise from 12 o'clock
    distance: float # 1.0 = parent's average radius

class Anchor(BaseModel):
    target: str
    point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"]
    offset: Union[OffsetCartesian, OffsetPolar] = Field(default_factory=lambda: OffsetCartesian())

class Style(BaseModel):
    fill: Optional[str] = "#000000"
    stroke: Optional[str] = None
    stroke_width: Optional[float] = 1.0
    opacity: Optional[float] = 1.0

class BooleanOp(BaseModel):
    model_config = {"populate_by_name": True}
    type: Literal["union", "difference", "intersection"]
    with_ids: Union[str, List[str]] = Field(alias="with")

class SmoothingPolicy(BaseModel):
    type: Literal["all", "convex_only", "concave_only", "angle_threshold"] = "all"
    intensity: float = 0.0  # 0.0 to 1.0
    angle_range: Optional[List[float]] = None # [min, max] for angle_threshold

class BaseShape(BaseModel):
    id: str
    anchor: Optional[Anchor] = None
    rotation: float = 0.0
    scale: Union[float, List[float]] = 1.0 # scalar or [sx, sy]
    is_visible: bool = True
    style: Style = Field(default_factory=Style)
    boolean_ops: List[BooleanOp] = Field(default_factory=list)
    smoothing: Optional[SmoothingPolicy] = None
    allow_occlusion: bool = False

class Circle(BaseShape):
    type: Literal["circle"] = "circle"
    radius: float

class Rectangle(BaseShape):
    type: Literal["rectangle"] = "rectangle"
    width: float
    height: float

class Capsule(BaseShape):
    type: Literal["capsule"] = "capsule"
    width: float
    height: float

class Polygon(BaseShape):
    type: Literal["polygon"] = "polygon"
    points: List[List[float]] # List of [x, y]
    initial_rotation: float = 0.0

class Instantiate(BaseShape):
    type: Literal["instantiate"] = "instantiate"
    source: str

Shape = Union[Circle, Rectangle, Capsule, Polygon, Instantiate]

class CSGScript(BaseModel):
    cycle_summary: str = Field(description="A concise summary of what this cycle aims to achieve.")
    shapes: List[Shape]
