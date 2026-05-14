# SVG Agent: A REPL Generative Vector AI

SVG Agent is a sophisticated multi-agent system designed to generate and iteratively refine vector graphics through **Numerical Spatial Reasoning**. Unlike standard text-to-image models that generate static rasters, this agent thinks in geometric primitives, constraints, and deterministic resolution.

## Team: **Group 32** - Domain B: **Agentic AI**
- Jayanth Reddy Yerabolu (SE23UCSE080)
- Beerelli Anvesh (SE23UCSE035)
- Amit Verma (SE23UCSE020)
- Sutrave Tanishq (SE23UCSE168)
- Nagarjun Maharana (SE23UCSE115)


## 🚀 Key Features

- **Iterative Design Loop**: A "Think-Code-Critique" cycle where a Strategist plans, a Coder implements, and an Art Director (VLM) evaluates.
- **Numerical Spatial Reasoning**: Uses a specialized 10x10 coordinate grid and bounding box metadata to allow LLMs to "see" and "correct" geometry with pixel precision.
- **Deterministic Geometry Engine**: Built on **Google Skia**, featuring topological anchor resolution (parent-child relationships) and Constructive Solid Geometry (CSG) boolean operations.
- **Delta-Based Updates**: Minimizes token usage by transmitting only script changes (add/modify/delete) between agents.
- **Rich Observability**: Every session is fully logged in an atomic ledger (`session_log.json`), capturing every raw LLM transaction, generated script, and rendered asset.

## 🛠️ Architecture at a Glance

The system is composed of four primary layers:
1.  **Orchestration Layer**: Manages session state and the flow of data between agents.
2.  **Reasoning Layer**: Powered by LLMs (e.g., GPT-4o) using `instructor` for strict Pydantic validation.
3.  **Geometry Engine**: Resolves abstract shape definitions into 2D world-space coordinates.
4.  **Rendering Pipeline**: Produces high-fidelity PNGs, production SVG files, and specialized VLM debug overlays.

## 📥 Installation

This project uses `uv` for fast, reproducible Python environment management.

```bash
# Clone the repository
git clone <repo-url>
cd svg-agent
uv venv

# Install dependencies
uv sync
```

## 🎮 Usage

Run the agent with a natural language prompt:

```bash
uv run python cli.py "a rocket"
```

### Options:
- `--cycles`: Set maximum iteration cycles (default: 15).
- `--output`: Specify a custom output directory (default: `output/`).

## 📁 Output Structure

Each session creates a unique timestamped directory:
```text
output/YYYYMMDD_HHMMSS_<prompt>/
├── session_log.json         # Full audit trail of LLM transactions
└── cycles/
    ├── cycle_N.svg          # Production vector output
    ├── cycle_N.png          # High-fidelity raster
    └── cycle_N_debug.png    # VLM vision layer with grid/metadata
```

## 🎨 Demos

| Prompt | Resulting SVG |
| :--- | :--- |
| "A beach villa with snowy mountains" | ![Beach Villa](examples/beach-villa-mountain.svg) |
| "A futuristic space tech logo" | ![Space Tech Logo](examples/logo-space-tech.svg) |
| "rocket" | ![Rocket](examples/rocket.svg) |
| "watermelon" | ![Watermelon](examples/watermelon.svg) |
| "A cute panda" | ![Panda](examples/panda.svg) |
| "A bunny girl" | ![Bunny Girl](examples/bunny-girl.svg) |

## 🧠 Core Algorithms

- **Topological Solver**: Handles complex shape hierarchies using Kahn's algorithm to ensure parents are resolved before children.
- **State Tracking**: Maintains a persistent world-state, allowing agents to perform relative movements and complex transformations.
- **Visual Feedback Loop**: Translates 2D visual errors into numerical corrections using a 1000x1000 coordinate system.