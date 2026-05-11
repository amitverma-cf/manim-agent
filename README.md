# Vector Agent: Autonomous Design Engine

Vector Agent is an AI-powered design engine that generates high-fidelity vector graphics (SVGs) through a self-correcting, autonomous feedback loop. It combines a Skia-based geometry engine with a "Thinker-Coder" architecture to transform text prompts into sophisticated, layered vector art using strict numerical spatial reasoning.

## 🚀 The Core Philosophy

### 1. Pure Bezier Architecture
The agent does not use primitive shapes (circles, rectangles). Every element is a **Bezier Path** (`d` attribute). This forces the LLM to understand and manipulate geometry at the path level. The system only supports standard commands (`M`, `L`, `H`, `V`, `Q`, `C`, `Z`); Arcs (`A`) are forbidden to ensure engine-agnostic rendering. Complex shapes like circles are constructed using 4-segment Cubic Bezier approximations.

### 2. Strict Numerical Synchronization
The system operates on a shared mathematical language. Every cycle, a **Vision-Language Model (VLM)** acts as an Art Director, analyzing a debug render overlaid with absolute pixel coordinates. It provides corrections in exact `XxY` format, which the **Strategist** and **Coder** use to calculate precise geometric deltas.

### 3. Absolute & Anchor-Based Positioning
- **Absolute Mode (Roots)**: If no parent is specified, the coordinates in the SVG `d` string are treated as absolute world coordinates on the 1000x1000 canvas.
- **Relative Mode (Children)**: Shapes can be anchored to 9 key points of their parents. The engine automatically calculates the world-space translation required to align these anchors, allowing for complex, nested hierarchical designs.

---

## 🏗️ System Architecture

The agent operates in a continuous **Autonomous Design Loop**:

1.  **Strategist (Thinker)**: Analyzes the prompt and a **Compressed History** (geometric metadata summaries). It generates a high-level `StrategicPlan`, deciding between `CONTINUE`, `FINISH`, or `RESTART` (a hard pivot for failing designs).
2.  **Technical Coder**: Receives the plan and updates the cumulative `CSGScript`. It performs precise pixel math to translate the Strategist's numerical targets into SVG path data.
3.  **Geometry Engine (Skia)**:
    - Parses paths using a robust internal regex-based parser.
    - Resolves the anchor hierarchy via topological sorting.
    - Applies rotation, scaling, and translation matrices in world-space.
    - Executes **PathOps** (Union, Difference, Intersection).
4.  **Renderer (Skia)**: Generates a production SVG/PNG and an annotated **Debug Render** for AI evaluation.
5.  **Art Director (VLM)**: Receives the Debug Render and an **Exact Resolved Metadata** text block. It critiques the output numerically using the visible 10x10 grid.

---

## 📂 Codebase Overview

The codebase is a flat 7-module structure designed for maximum context efficiency and speed.

### Core Modules
| File | Role | Key Technology |
| :--- | :--- | :--- |
| **`cli.py`** | Entry point | `asyncio`, `argparse` |
| **`src/agent.py`** | Orchestrator | `Pipeline`, `History Compression`, `RESTART` Logic |
| **`src/planner.py`** | AI Logic | `instructor`, `Numerical Spatial Reasoning` |
| **`src/models.py`** | Data Schema | `Pydantic v2`, `ResolvedMetadata` |
| **`src/engine.py`** | Geometry Math | `skia-python`, `Absolute World-Space Resolver` |
| **`src/renderer.py`** | Asset Export | `10x10 Pixel Grid Overlay` |
| **`src/utils.py`** | Utilities | `VLM`, `LLM Transaction Logger (100 entries)` |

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
uv sync
```

### Usage
```bash
# Generate a graphic (The agent decides when it's done)
uv run python cli.py "A minimalist panda logo"
```

## 📁 Output Structure
Results are stored in timestamped folders within `output/`:
- `cycles/`: PNG/SVG snapshots and **Debug Renders** of every iteration.
- `session_log.json`: The complete audit trail of design thoughts and visual feedback.
