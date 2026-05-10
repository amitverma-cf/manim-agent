# Algorithmic Codebase Manual (Refactored V8 - Advanced Loop Control)

This document provides an exhaustive breakdown of the Vector Agent codebase. The system is ultra-compressed into a 7-module architecture focused on autonomy and geometric precision.

**Total Core Files**: 7 Python (`src/*.py`), 1 Entry Point (`cli.py`), 1 Configuration (`pyproject.toml`).

---

## 1. Entry Point

### cli.py
- **Role**: Unified CLI. Handles prompt input and loop constraints.
- **Action**: Initializes the `Pipeline` from `src/agent.py`.

---

## 2. System Orchestration

### src/agent.py
- **Core Logic**: `Pipeline` class.
- **Advanced Loop Control**: 
  - Iteratively calls the `Planner` to think and code.
  - **RESTART Action**: Discards `current_script_json`, resets `last_png`, and logs a system "Hard Restart" to the history while continuing the loop. This allows the model to pivot if a design is "beyond repair".
  - Manages `session_log.json` for full auditability.

### src/models.py
- **Framework**: Pydantic v2.
- **Key Models**: 
  - `Shape`: Definition for `bezier_path` with anchors and transforms.
  - `StrategicPlan`: Includes status literals: `CONTINUE`, `FINISH`, `RESTART`.
  - `CSGScript`: The cumulative state of the design.

---

## 3. AI Intelligence

### src/planner.py
- **Framework**: `instructor` (OpenAI-compatible).
- **Mode**: `MD_JSON` (Resilient to model reasoning noise).
- **Algorithm**:
  - `think()`: Strategizes based on visual history. Now includes explicit decision logic for `RESTART` vs `CONTINUE`.
  - `code()`: Generates/Updates the cumulative Pydantic script.

---

## 4. Geometry Engine

### src/engine.py
- **Framework**: `skia-python` (Skia C++ Bindings).
- **Core Algorithms**: 
  - **Custom SVG Parser**: Manual regex-based parser for `M, L, H, V, Q, C, Z` to bypass binding inconsistencies.
  - **Anchor Resolution**: Topological sort of shape dependencies to resolve parent-child transforms.
  - **Path Centering**: Every path is centered at its bounding box origin before transforms.

---

## 5. Rendering & Utilities

### src/renderer.py
- **Framework**: Native `skia.Surface`.
- **Logic**: Renders resolved Skia paths with anti-aliasing directly to PNG and SVG.

### src/utils.py
- **VLMClient**: Encodes images to Base64 and obtains structured critiques from vision models.
- **Geometry Helpers**: 2D transformation matrices and anchor mapping logic.

---

## 6. Metadata

### pyproject.toml
- **Dependencies**: `skia-python`, `instructor`, `openai`, `pydantic`, `numpy`.
- **Tooling**: Managed by `uv`.
