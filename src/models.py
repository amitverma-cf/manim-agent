from typing import List, Optional, Union, Literal, Dict, Any
from pydantic import BaseModel, Field

# --- Internal Real Models ---

class Anchor(BaseModel):
    target: str
    point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"]
    child_point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"] = "center"
    offset_x: float = 0.0
    offset_y: float = 0.0

class Style(BaseModel):
    fill: Optional[str] = "#000000"
    stroke: Optional[str] = None
    stroke_width: Optional[float] = 1.0
    opacity: Optional[float] = 1.0

class BooleanOp(BaseModel):
    model_config = {"populate_by_name": True}
    type: Literal["union", "difference", "intersection"]
    with_ids: Union[str, List[str]] = Field(alias="with")

class BaseShape(BaseModel):
    id: str
    anchor: Optional[Anchor] = None
    rotation: float = 0.0
    scale: Union[float, List[float]] = Field(default_factory=lambda: [1.0, 1.0])
    is_visible: bool = True
    style: Style = Field(default_factory=Style)
    boolean_ops: List[BooleanOp] = Field(default_factory=list)

class BezierPath(BaseShape):
    type: Literal["bezier_path"] = "bezier_path"
    d: str # SVG path data

Shape = BezierPath

class CSGScript(BaseModel):
    shapes: List[Shape] = Field(default_factory=list)
    def get_real_shapes(self) -> List[Shape]: return self.shapes

# --- Communication Model ---

class ToolShape(BaseModel):
    id: str = Field(..., description="Unique ID")
    type: Literal["bezier_path"] = Field("bezier_path")
    d: str = Field(..., description="SVG path data")
    anchor_target: str = ""
    anchor_point: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"] = "center"
    child_anchor: Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"] = "center"
    offset_x: float = 0.0
    offset_y: float = 0.0
    fill: str = Field(..., description="Hex color (e.g. #FF0000). Use #FFFFFF for background.")
    stroke: str = "none"
    stroke_width: float = 0.0
    opacity: float = 1.0
    rotation: float = 0.0
    scale_x: float = 1.0
    scale_y: float = 1.0
    bool_target: str = ""
    bool_target_op: Literal["none", "union", "difference", "intersection"] = "none"

    def to_real_shape(self) -> Shape:
        style = Style(fill=self.fill if self.fill != "none" else None, 
                      stroke=self.stroke if self.stroke != "none" else None, 
                      stroke_width=self.stroke_width, opacity=self.opacity)
        anchor = Anchor(target=self.anchor_target, point=self.anchor_point, child_point=self.child_anchor, 
                        offset_x=self.offset_x, offset_y=self.offset_y)
        
        boolean_ops = []
        if self.bool_target and self.bool_target_op != "none":
            # Using model_validate with a dict to bypass Pylance alias confusion
            boolean_ops.append(BooleanOp.model_validate({"type": self.bool_target_op, "with": self.bool_target}))
            
        return BezierPath(id=self.id, anchor=anchor if self.anchor_target else None, rotation=self.rotation, 
                          scale=[self.scale_x, self.scale_y], style=style, d=self.d, boolean_ops=boolean_ops)

class ToolShapeUpdate(BaseModel):
    d: Optional[str] = None
    anchor_target: Optional[str] = None
    anchor_point: Optional[Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"]] = None
    child_anchor: Optional[Literal["center", "n", "s", "e", "w", "ne", "nw", "se", "sw"]] = None
    offset_x: Optional[float] = None
    offset_y: Optional[float] = None
    fill: Optional[str] = None
    stroke: Optional[str] = None
    stroke_width: Optional[float] = None
    opacity: Optional[float] = None
    rotation: Optional[float] = None
    scale_x: Optional[float] = None
    scale_y: Optional[float] = None
    bool_target: Optional[str] = None
    bool_target_op: Optional[Literal["none", "union", "difference", "intersection"]] = None

class DeltaAction(BaseModel):
    action: Literal["add", "modify", "delete"]
    id: str
    add_shape: Optional[ToolShape] = None
    modify_updates: Optional[ToolShapeUpdate] = None

class StrategicPlan(BaseModel):
    analysis: str = Field(..., description="Visual evaluation of progress.")
    status: Literal["CONTINUE", "FINISH", "RESTART"] = Field(..., description="CONTINUE if fixable, FINISH if done, RESTART if beyond repair.")

class StrategicDelta(BaseModel):
    actions: List[DeltaAction] = Field(..., description="List of actions to apply to the baseline script.")

class ResolvedMetadata(BaseModel):
    id: str
    cx: float
    cy: float
    w: float
    h: float
    fill: Optional[str] = None
    visible: bool = True

    def to_summary(self) -> str:
        return f"[{self.id}: center={self.cx:.0f}x{self.cy:.0f}, size={self.w:.0f}x{self.h:.0f}, fill={self.fill or 'none'}]"

# --- Ledger Models ---

class SessionLedger(BaseModel):
    root_prompt: str
    status: Literal["active", "completed", "failed"] = "active"
    history: List[Dict[str, Any]] = Field(default_factory=list)
    output_files: List[Dict[str, Any]] = Field(default_factory=list)
    compressed_history: List[str] = Field(default_factory=list)
    llm_transactions: List[Dict[str, Any]] = Field(default_factory=list)