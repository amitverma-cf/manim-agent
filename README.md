# Parametric CSG Vector Agent (V2)

An autonomous **REPL Agent** that designs high-quality vector graphics through an iterative **Read-Eval-Print-Loop**. The agent continuously reads its internal state, evaluates geometric possibilities, prints (renders) the result, and loops back based on multimodal feedback.

## 🚀 Key Features

- **Autonomous REPL Workflow:** Operates as a self-correcting loop that treats vector graphics as code to be executed, inspected, and refined.
- **Visual Intelligence (Multimodal):** The agent "sees" its own rendered output (PNG) in every cycle to improve spatial awareness and aesthetic balance.
- **Advanced Geometry Resolver:** 
  - **Topological Sorting:** Automatically resolves shape dependencies (Anchors, Instantiations, Booleans) in the correct order.
  - **Absolute Pixel Offsets:** Child shapes are positioned using absolute pixel offsets relative to parent anchor points, ensuring precision.
- **Intuitive Boolean Logic:** Supports "Targeted" booleans (e.g., "I am a hole, subtract me from the body") and multi-step boolean chains.
- **Automated Art Director (VLM):** A multimodal VLM analyzes every cycle to provide structured visual feedback on composition, color, and symmetry.
- **Deterministic Auditor:** Scans geometry for technical violations like zero-mass shapes and canvas overflows.

## 🏗️ Architecture

1.  **Planner (LLM):** Generates a flattened CSG script optimized for LLM reasoning.
2.  **Engine (Geometry):** A Shapely-based resolver that handles parametric transforms and booleans.
3.  **Auditor (Structural):** Performs automated geometric validation.
4.  **Director (VLM):** Provides high-level artistic critique and approvals.
5.  **Ledger:** A persistent JSON transaction log managing the session lifecycle.

## 🎮 CSG Script Schema (Flattened)

The agent uses a hyper-flattened schema to maximize LLM performance:

| Field | Description |
| :--- | :--- |
| `id` | Unique identifier for the shape. |
| `type` | `circle`, `rectangle`, `capsule`, `polygon`, `instantiate`. |
| `anchor_target` | ID of the parent shape (empty for root). |
| `anchor_point` | `center`, `n`, `s`, `e`, `w`, `ne`, `nw`, `se`, `sw`. |
| `offset_x/y` | Absolute pixel offsets (0-1000 for root, +/- pixels for child). |
| `bool_target` | ID of the shape to be modified by this one. |
| `bool_target_op` | The operation to apply to the target (`difference`, `union`). |

## 🛠️ Installation

### Prerequisites
- **Python 3.12+**
- **uv** (Package manager)
- **Cairo:** (Optional but recommended for PNG)

### Setup
```powershell
uv sync
copy .env.example .env
# Add your API keys to .env
```

## 📜 License
MIT
