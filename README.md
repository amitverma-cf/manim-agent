# Vector Agent: Autonomous Design Engine

Vector Agent is an AI-powered design engine that generates high-fidelity vector graphics (SVGs) through a self-correcting, autonomous feedback loop. It combines a Skia-based geometry engine with a "Thinker-Coder" architecture to transform text prompts into sophisticated, layered vector art.

## 🚀 The Core Philosophy

### 1. Pure Bezier Architecture
The agent does not use primitive shapes (circles, rectangles). Every element is a **Bezier Path** (`d` attribute). This forces the LLM to understand and manipulate geometry at the path level, enabling far more complex and organic designs than traditional primitive-based agents.

### 2. Tight Visual Feedback (VLM)
The system doesn't just "guess" geometry. Every cycle, a **Vision-Language Model (VLM)** acts as an Art Director, analyzing the latest render to identify aesthetic flaws, spatial misalignments, or missing details. This feedback is fed back into the Strategist for the next iteration.

### 3. Absolute & Anchor-Based Positioning
- **Canvas**: Exactly 1000x1000 coordinate space.
- **Anchors**: Shapes can be anchored to 9 key points (center, n, s, e, w, ne, nw, se, sw) of their parents, creating complex nested hierarchies.
- **Path Centering**: The engine automatically centers all Bezier paths to (0,0) before applying rotations, scales, and translations, making anchor math predictable and robust.

---

## 🏗️ System Architecture

The agent operates in a continuous **Autonomous Design Loop**:

1.  **Strategist (Thinker)**: Analyzes the prompt and previous visual critiques. It generates a high-level `StrategicPlan`, deciding between three actions:
    -   **`CONTINUE`**: Refine the current design.
    -   **`FINISH`**: Complete the session (Design is satisfactory).
    -   **`RESTART`**: Discard the current script and pivot to a new direction if the design is "beyond repair".
2.  **Technical Coder**: Receives the plan and the current design script. It updates the cumulative `CSGScript`, adding or modifying shapes to match the strategist's intent.
3.  **Geometry Engine (Skia)**:
    - Resolves the anchor hierarchy (topological sort).
    - Applies transforms (Rotation, Scale, Translation).
    - Executes **PathOps** (Boolean Union, Difference, Intersection).
4.  **Renderer (Skia)**: Generates high-fidelity SVG and PNG assets.
5.  **Art Director (VLM)**: Critiques the output and provides coordinates for improvement, restarting the loop.

---

## 📂 Codebase Overview

The codebase is designed for maximum efficiency with a flat `src/` structure where each file has a specific, isolated responsibility.

### Core Modules
| File | Role | Key Technology |
| :--- | :--- | :--- |
| **`cli.py`** | Entry point | `asyncio`, `argparse` |
| **`src/agent.py`** | Orchestrator | `Pipeline`, `LedgerManager`, `RESTART` Logic |
| **`src/planner.py`** | AI Logic | `instructor`, `OpenAI API`, `MD_JSON` mode |
| **`src/models.py`** | Data Schema | `Pydantic v2`, `StrategicPlan` actions |
| **`src/engine.py`** | Geometry Math | `skia-python`, `numpy`, Custom SVG Parser |
| **`src/renderer.py`** | Asset Export | `skia.Surface` |
| **`src/utils.py`** | Utilities | `VLM`, 2D Math helpers |

### Technical Highlights
- **`instructor` Integration**: All LLM calls use the `instructor` library to guarantee 100% Pydantic compliance and structured design thinking.
- **Advanced Loop Control**: Strategist can pivot via `RESTART`, clearing the script but retaining history context.
- **Custom Path Parser**: A robust manual parser in `src/engine.py` ensures the agent can handle complex SVG `d` strings regardless of specific Skia binding versions.
- **Atomic Persistence**: Session logs are written using a `.tmp` swap strategy to prevent file-locking issues on Windows.

---

## 🎨 Demos

| Prompt | Resulting SVG |
| :--- | :--- |
| "A beach villa with snowy mountains" | ![Beach Villa](examples/beach-villa-mountain.svg) |
| "A futuristic space tech logo" | ![Space Tech Logo](examples/logo-space-tech.svg) |
| "rocket" | ![Rocket](examples/rocket.svg) |
| "watermelon" | ![Watermelon](examples/watermelon.svg) |

---

## 🛠️ Getting Started

### Prerequisites
- Python 3.12+
- `uv` package manager (recommended)
- OpenAI-compatible API key (with VLM support)

### Installation
```bash
# Clone the repository
git clone https://github.com/amitverma-cf/vector-agent.git
cd vector-agent

# Install dependencies
uv sync
```

### Usage
```bash
# Generate a graphic with autonomous stopping
uv run python cli.py "A professional logo for a high-end coffee shop"

# Run with a specific cycle limit
uv run python cli.py "A minimalist sunset" --cycles 5
```

## 📁 Output Structure
Results are stored in timestamped folders within `output/`:
- `cycles/`: PNG/SVG snapshots of every design iteration.
- `session_log.json`: The complete audit trail of design thoughts, scripts, and visual feedback.
