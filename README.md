# Parametric CSG Vector Agent (V2)

An autonomous **REPL Agent** that designs high-quality vector graphics through an iterative **Read-Eval-Print-Loop**. The agent continuously reads its internal state, evaluates geometric possibilities, prints (renders) the result, and loops back based on multimodal feedback.

## 🚀 Key Features

- **Autonomous REPL Workflow:** Operates as a self-correcting loop that treats vector graphics as code to be executed, inspected, and refined.
- **Visual Intelligence (Multimodal):** The agent "sees" its own rendered output (PNG) in every cycle to improve spatial awareness and aesthetic balance.
- **Parametric CSG Engine:** Uses Shapely to perform robust Boolean operations (Union, Difference, Intersection) on complex polygons and primitives.
- **Relative Dependency Graph:** Shapes are positioned using a parent-child anchor system (Cartesian or Polar), allowing for stable, scalable designs.
- **Automated Art Director (VLM):** A multimodal VLM analyzes every cycle to provide structured visual feedback on composition, color, and symmetry.
- **Deterministic Auditor:** Automatically detects technical violations like zero-mass shapes, canvas overflows, and redundant occlusions.
- **Best-of Selection:** Heuristic scoring system ensures the agent returns the most successful iteration, even if it fails to reach "final approval."

## 🏗️ Architecture

The project follows a recursive **Plan -> Act -> Validate -> Critique** lifecycle:

1.  **Planner (LLM):** Generates a declarative CSG script based on the prompt and history.
2.  **Engine (Geometry):** Resolves the anchor graph and executes Boolean operations to produce SVG/PNG files.
3.  **Auditor (Structural):** Scans the geometry for mathematical validity.
4.  **Director (VLM):** Provides visual analysis and artistic guidance.
5.  **Ledger:** A persistent JSON transaction log that manages the full session state.

## 🛠️ Installation

### Prerequisites
- **Python 3.12+**
- **uv** (Recommended package manager)
- **Cairo:** Required for PNG export.
  - *Windows:* Pre-bundled DLLs are automatically detected in the project folder.
  - *Linux:* `sudo apt-get install libcairo2`
  - *macOS:* `brew install cairo`

### Setup
1. Clone the repository and navigate to the root.
2. Install dependencies and set up the virtual environment:
   ```powershell
   uv venv
   uv sync
   ```
3. Configure your environment variables:
   ```powershell
   copy .env.example .env
   ```
   Edit `.env` and add your `LLM_API_KEY` and `LLM_BASE_URL` (supports OpenAI-compatible APIs like Gemini 1.5 Pro/Flash).

## 🎮 Usage

Run the agent with a descriptive prompt:

```powershell
uv run python main.py "A futuristic logo for a space exploration agency"
```

### Advanced Options
- `--cycles N`: Set the maximum number of iterative cycles (default: 10).
- `--output dir`: Specify a custom directory for session data and cycles.

## 📂 Project Structure

```text
svg_agent/
├── src/
│   ├── models/         # Pydantic schemas for scripts and ledger
│   ├── engine/         # Geometry resolver, primitives, and renderer
│   ├── planner/        # LLM compiler and prompt engineering
│   ├── auditor/        # Structural validation logic
│   ├── director/       # VLM client and critique parser
│   └── pipeline.py     # Main execution loop orchestration
├── main.py             # CLI Entry point
└── output/             # Session history, SVG, and PNG outputs
```

## 📜 License
MIT
