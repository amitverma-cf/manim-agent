import re
from typing import List, Tuple
from ..models.ledger_schema import DirectorCritique

def parse_vlm_critique(text: str) -> Tuple[bool, List[DirectorCritique]]:
    approved = "STATUS: APPROVED" in text
    
    critiques = []
    lines = text.split("\n")
    global_text = []
    
    for line in lines:
        line = line.strip()
        if not line: continue
        
        # Match - id: message
        match = re.match(r'^-\s*([a-zA-Z0-9_]+):\s*(.*)', line)
        if match:
            layer_id = match.group(1)
            message = match.group(2)
            critiques.append(DirectorCritique(id=layer_id, message=message))
        elif "STATUS:" not in line:
            global_text.append(line)
            
    if global_text:
        critiques.append(DirectorCritique(id=None, message=" ".join(global_text)))
        
    return approved, critiques
