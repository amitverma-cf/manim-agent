from typing import List, Optional, Union, Literal, Dict
from pydantic import BaseModel, Field

# --- Internal Real Models (Unchanged for Geometry Engine) ---

class OffsetCartesian(BaseModel):
    x: float = 0.0
    y: float = 0.0

class OffsetPolar(BaseModel):
    angle: float
    distance: float

class Anchor(BaseModel):
    target: str
    point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"]
    child_point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"] = "center"
    offset: Union[OffsetCartesian, OffsetPolar] = Field(default_factory=OffsetCartesian)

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
    intensity: float = 0.0
    angle_range: Optional[List[float]] = None

class BaseShape(BaseModel):
    id: str
    anchor: Optional[Anchor] = None
    rotation: float = 0.0
    scale: Union[float, List[float]] = 1.0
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
    points: List[List[float]]
    initial_rotation: float = 0.0

class Instantiate(BaseShape):
    type: Literal["instantiate"] = "instantiate"
    source: str

Shape = Union[Circle, Rectangle, Capsule, Polygon, Instantiate]

# --- Hyper-Flattened Tool Model (For LLM Communication) ---

class ToolShape(BaseModel):
    """
    Hyper-flattened model to avoid ANY nested objects or anyOf/Unions that confuse Gemini.
    """
    id: str
    type: Literal["circle", "rectangle", "capsule", "polygon", "instantiate"]
    
    # Primitives
    radius: float = 100.0
    width: float = 200.0
    height: float = 100.0
    points: List[List[float]] = Field(default_factory=lambda: [[0,0], [100,0], [100,100]])
    source: str = ""
    
    # Placement
    anchor_target: str = "" # Empty means root
    anchor_point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"] = "center"
    child_anchor: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"] = "center"
    offset_x: float = 0.0
    offset_y: float = 0.0
    
    # Appearance
    fill: str = "#000000"
    stroke: str = "none"
    stroke_width: float = 1.0
    opacity: float = 1.0
    rotation: float = 0.0
    scale: float = 1.0 # Simplified to scalar for LLM
    
    # Logic
    is_visible: bool = True
    
    # Booleans (Up to 3 slots for LLM convenience)
    bool_op_1: Literal["none", "union", "difference", "intersection"] = "none"
    bool_with_1: str = "" # Targets to use as tools for THIS shape
    
    bool_op_2: Literal["none", "union", "difference", "intersection"] = "none"
    bool_with_2: str = ""
    
    # Subtractive Shortcut (Inverse Boolean)
    # If set, THIS shape acts as a tool of 'type' on 'target'
    bool_target: str = "" 
    bool_target_op: Literal["none", "union", "difference", "intersection"] = "none"
    
    # Smoothing
    smooth_type: Literal["none", "all", "convex_only", "concave_only"] = "none"
    smooth_intensity: float = 0.0

    def to_real_shape(self, all_tool_shapes: List['ToolShape'] = None) -> Shape:
        # Map flattened fields to nested models
        style = Style(fill=self.fill if self.fill != "none" else None, 
                      stroke=self.stroke if self.stroke != "none" else None, 
                      stroke_width=self.stroke_width, 
                      opacity=self.opacity)
        
        anchor = Anchor(
            target=self.anchor_target,
            point=self.anchor_point,
            child_point=self.child_anchor,
            offset=OffsetCartesian(x=self.offset_x, y=self.offset_y)
        )
            
        boolean_ops = []
        # Normal Booleans
        for i in [1, 2]:
            op_val = getattr(self, f"bool_op_{i}")
            with_val = getattr(self, f"bool_with_{i}")
            if op_val != "none" and with_val:
                with_ids = [s.strip() for s in with_val.split(",") if s.strip()]
                boolean_ops.append(BooleanOp(type=op_val, with_ids=with_ids))
        
        # Note: bool_target is handled by the Resolver/Pipeline because it modifies OTHER shapes.
        # But we can encode it into the Shape object if we want the engine to handle it.
        # However, BaseShape doesn't have a 'bool_target' field.
        # We'll stick to 'to_real_shape' returning a single shape, 
        # and the Resolver/Pipeline will handle the cross-references.
            
        smoothing = None
        if self.smooth_type != "none":
            smoothing = SmoothingPolicy(type=self.smooth_type, intensity=self.smooth_intensity)

        base_args = {
            "id": self.id,
            "anchor": anchor,
            "rotation": self.rotation,
            "scale": self.scale,
            "is_visible": self.is_visible,
            "style": style,
            "boolean_ops": boolean_ops,
            "smoothing": smoothing
        }

        if self.type == "circle":
            return Circle(radius=self.radius, **base_args)
        elif self.type == "rectangle":
            return Rectangle(width=self.width, height=self.height, **base_args)
        elif self.type == "capsule":
            return Capsule(width=self.width, height=self.height, **base_args)
        elif self.type == "polygon":
            return Polygon(points=self.points, **base_args)
        elif self.type == "instantiate":
            return Instantiate(source=self.source, **base_args)
        raise ValueError(f"Unknown type: {self.type}")

class CSGScript(BaseModel):
    cycle_summary: str = Field(description="A concise summary of what this cycle aims to achieve.")
    shapes: List[ToolShape]

    def get_real_shapes(self) -> List[Shape]:
        # Handle bool_target mapping before converting to real shapes
        # We need to inject the boolean ops into the target shapes
        real_shapes_map: Dict[str, Shape] = {}
        
        # 1. Create a lookup for ToolShapes
        tool_map = {s.id: s for s in self.shapes}
        
        # 2. First pass: Identify all bool_target intentions
        for s in self.shapes:
            if s.bool_target and s.bool_target_op != "none":
                target_ids = [tid.strip() for tid in s.bool_target.split(",") if tid.strip()]
                for tid in target_ids:
                    if tid in tool_map:
                        target_tool = tool_map[tid]
                        # Inject a virtual boolean op into the target
                        # We use a naming convention or a hidden field?
                        # Let's just manually append to the boolean_ops after conversion.
                        pass

        # 3. Conversion with Injection
        shapes_list = []
        for s_tool in self.shapes:
            s_real = s_tool.to_real_shape()
            real_shapes_map[s_real.id] = s_real
            shapes_list.append(s_real)
            
        # 4. Inject bool_target ops
        for s_tool in self.shapes:
            if s_tool.bool_target and s_tool.bool_target_op != "none":
                target_ids = [tid.strip() for tid in s_tool.bool_target.split(",") if tid.strip()]
                for tid in target_ids:
                    if tid in real_shapes_map:
                        target_real = real_shapes_map[tid]
                        target_real.boolean_ops.append(
                            BooleanOp(type=s_tool.bool_target_op, with_ids=[s_tool.id])
                        )
                        # Hide the tool shape if it's acting on a target
                        real_shapes_map[s_tool.id].is_visible = False
                        
        return shapes_list
