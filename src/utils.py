import os
import base64
import json
import math
import numpy as np
from typing import Optional, List, Dict, Any, Tuple, Union, cast
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class VLMClient:
    def __init__(self, model_name: Optional[str] = None):
        self.model = model_name or os.getenv("LLM_MODEL") or "gpt-4o"
        self.client = OpenAI(
            api_key=os.getenv("LLM_API_KEY") or "EMPTY", 
            base_url=os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1"
        )
    def get_critique(self, prompt: str, image_path: str, metadata: str = "") -> str:
        if not os.path.exists(image_path): return json.dumps({"approved": False, "analysis": "No image"})
        with open(image_path, "rb") as f: img_b64 = base64.b64encode(f.read()).decode('utf-8')
        sys_p = (
            "You are the Art Director. You MUST provide a STRICT NUMERICAL critique. "
            "The image has a 10x10 coordinate grid with absolute pixel (XxY) labels in blue. "
            "Shapes have red bounding boxes with black labels: ID(cx:Xxcy:YxWxH). "
            f"Critique against: '{prompt}'. "
            "REQUIRED JSON FORMAT:\n"
            "{\n"
            "  \"analysis\": \"Prose analysis using specific blue XxY pixel coordinates and shape IDs.\",\n"
            "  \"corrections\": [\n"
            "    {\"id\": \"shape_id\", \"instruction\": \"Move cx:500xcy:500 to 562x500\", \"grid_box\": \"400x400\"}\n"
            "  ]\n"
            "}\n"
            "Rules: 1. Use XxY format for ALL spatial references. 2. Reference the specific blue grid boxes by their XxY labels. 3. JSON ONLY."
        )
        user_text = f"Critique this design numerically using the provided grid and metadata labels. \n\nEXACT SHAPE METADATA:\n{metadata}"
        payload = {
            "model": self.model, "max_tokens": 1024, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": sys_p}, 
                         {"role": "user", "content": [{"type": "text", "text": user_text}, 
                                                     {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}}]}]
        }
        try:
            resp = self.client.chat.completions.create(**payload)
            content = resp.choices[0].message.content
            log_llm_transaction(payload, {"choices": [{"message": {"content": content}}]})
            return content
        except Exception as e: return json.dumps({"approved": False, "analysis": f"Error: {e}"})

def get_rotation_matrix(deg: float) -> np.ndarray:
    rad = math.radians(deg); c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, -s], [s, c]])

def get_anchor_point_local(b: Tuple[float, float, float, float], p: str) -> Tuple[float, float]:
    minx, miny, maxx, maxy = b; cx, cy = (minx+maxx)/2, (miny+maxy)/2
    m = {"center":(cx,cy), "n":(cx,miny), "s":(cx,maxy), "e":(maxx,cy), "w":(minx,cy), 
         "ne":(maxx,miny), "nw":(minx,miny), "se":(maxx,maxy), "sw":(minx,maxy)}
    if p not in m:
        raise KeyError(f"Invalid anchor point '{p}'. Must be one of {list(m.keys())}")
    return m[p]

_LLM_LOG_CALLBACK = None

def set_llm_log_callback(callback):
    global _LLM_LOG_CALLBACK
    _LLM_LOG_CALLBACK = callback

def log_llm_transaction(req: Any, resp: Any):
    if _LLM_LOG_CALLBACK:
        _LLM_LOG_CALLBACK({"request": req, "response": resp})