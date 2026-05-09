# Parametric CSG Vector Agent

An autonomous vector-art agent that turns natural language prompts into SVG/PNG artwork through a ledger-driven feedback loop. The project treats vector images as executable geometry: an LLM proposes a CSG script, the engine resolves and renders it, deterministic checks inspect the structure, and a VLM critiques the visual result.

The current implementation focuses heavily on relative positioning. It adds a middle layer between the LLM and the geometry engine so the model is not left guessing how anchors, offsets, primitive dimensions, and body-part relationships actually resolve.

## Key Features

- **Ledger-driven Visual REPL:** Every cycle records the prompt, script, normalized script, resolved geometry, violations, repair packet, and rendered outputs.
- **Prompt Classification:** Prompts are classified into layout families such as full-body character, architecture, vehicle, landscape, or general icon.
- **Script Normalization:** Planner output is cleaned before execution. Primitive dimensions are made honest, role-aware defaults replace dangerous generic defaults, and broken full-body character attachments are snapped back to valid contact anchors.
- **Composite CSG Seeding:** If a prompt needs real constructed geometry, the system can seed or replace weak primitive-only scripts with composite scenes/logos that use Boolean difference, union, and intersection patterns.
- **Robust Planner Recovery:** Malformed model responses are parsed with relaxed JSON/Python-dict recovery, single-shape/list coercion, and deterministic fallback scripts when the model fails to return a valid plan.
- **Dual-Anchor Resolver:** Child shapes align one of their anchors to one of the parent anchors, then apply a local offset. Root offsets are absolute; child offsets are local nudges.
- **Resolved-State Reporting:** Each cycle records shape bounds, centers, roles, parent ids, anchor positions, component ids, and parent-child relationship distances.
- **Relationship Auditor:** Beyond zero-area and bounds checks, the auditor validates attachment gaps, containment, orientation, required roles, and connected components.
- **Repair Packets:** Normalizer messages, deterministic violations, and VLM critiques are merged into an ordered repair list for the next planner call.
- **Semantic SVG Output:** Rendered SVG paths include `id` and `data-shape-id` attributes so layers remain inspectable.
- **Debug Overlays:** Each cycle can emit a debug SVG/PNG with bounding boxes, anchor dots, labels, and parent-child lines.
- **VLM Art Direction:** The VLM still provides visual critique, but deterministic geometry facts now take priority.

## Runtime Loop

1. Initialize a ledger for the prompt.
2. Classify the prompt into a layout family and stage.
3. Ask the Planner for a full CSG script.
4. Recover malformed JSON if possible, or fall back to a deterministic composite seed.
5. Replace weak primitive-only scene/logo scripts with a composite CSG baseline.
6. Normalize the script, repair safe mechanical relationship errors, and record any schema or role warnings.
7. Resolve geometry through the graph-based dual-anchor engine.
8. Render clean SVG/PNG and debug SVG/PNG.
9. Build a resolved-state report from the engine output.
10. Run deterministic structural and relationship audits.
11. Skip VLM critique if hard blockers exist.
12. Otherwise, ask the VLM for visual critique.
13. Build a repair packet and append it to the ledger.
14. Repeat until approved or the cycle limit is reached.

## CSG Script Schema

The LLM-facing schema is intentionally flattened for model compatibility.

| Field | Description |
| :--- | :--- |
| `id` | Stable semantic identifier, such as `head`, `body`, `ear_l`, or `roof`. |
| `type` | `circle`, `rectangle`, `capsule`, `polygon`, or `instantiate`. |
| `radius` | Circle size. Ignored by capsules and rectangles. |
| `width`, `height` | Rectangle and capsule dimensions. Capsule orientation comes from these values. |
| `points` | Polygon points. |
| `anchor_target` | Parent shape id. Empty means the shape is a root. |
| `anchor_point` | Anchor on the parent: `center`, `n`, `s`, `e`, `w`, `ne`, `nw`, `se`, `sw`. |
| `child_anchor` | Anchor on this shape. |
| `offset_x`, `offset_y` | Absolute coordinates for roots; local displacement for children. |
| `rotation`, `scale` | Local transform inherited through parent hierarchy. |
| `bool_target`, `bool_target_op` | Shortcut for applying this shape as a Boolean tool to another shape. |
| `bool_op_1`, `bool_with_1` | Boolean operation applied to the current shape. |

## Relative Positioning Rules

Root shapes use canvas coordinates in a 1000x1000 viewBox. Child shapes should not use canvas coordinates. A child shape aligns its `child_anchor` to the parent `anchor_point`, then moves by `offset_x` and `offset_y`.

For attached body parts, offsets should usually be small. A head attached to a torso should use `body.n` to `head.s` with a small offset. Bunny ears should be narrow vertical capsules anchored to the top of the head. Eyes, nose, and mouth should be contained inside the head. Arms and legs should physically touch the torso or pelvis.

For full-body character prompts, the normalizer actively repairs common mechanical mistakes before rendering. It keeps the torso in a usable body-frame area, snaps the head to the torso, snaps ears to the head, snaps arms and legs to the torso, coerces ears and limbs into role-appropriate capsules, and inserts simple missing face/tail details for bunny-character prompts.

## Composite CSG Rules

The agent should not rely on flat standalone rectangles and circles for complex prompts. The core benefit of the system is composite geometry:

- Use `difference` for logo rings, crescent planets, windows, doors, shoreline cuts, tech notches, holes, and negative-space marks.
- Use `union` for same-colored clusters such as mountains, leaves, rays, badges, and modular icon marks.
- Use `intersection` for clipped highlights, inner regions, shine, masks, and insets.
- Use simple cutter shapes with `bool_target` and `bool_target_op` when a shape exists only to carve another shape.

If the model submits a weak primitive-only script for a scene or logo, the runtime can replace it with a deterministic composite seed. Space-tech logos get rings, orbit bands, crescent planets, rocket cutouts, and stars. Beach-villa prompts get layered mountains, a carved shoreline, villa wall cutouts, roof, garden, and palm elements.

## Important Modules

| Module | Purpose |
| :--- | :--- |
| `src/pipeline.py` | Orchestrates planning, normalization, resolving, rendering, auditing, VLM critique, and repair packets. |
| `src/planner/compiler.py` | Calls the LLM and parses CSG tool output. |
| `src/planner/normalizer.py` | Applies role-aware primitive contracts and reports suspicious schema or positioning choices. |
| `src/semantics.py` | Classifies prompts and infers shape roles from ids and prompt context. |
| `src/templates.py` | Provides deterministic composite seed scripts and upgrades weak primitive-only baselines. |
| `src/engine/resolver.py` | Resolves anchors, transforms, instantiation, and Boolean operations. |
| `src/engine/reporting.py` | Builds resolved geometry and relationship reports. |
| `src/engine/renderer.py` | Emits semantic SVG/PNG and debug overlay artifacts. |
| `src/auditor/structural.py` | Runs geometric, relationship, orientation, containment, role, and connectivity checks. |
| `src/repair.py` | Merges deterministic and visual feedback into ordered repair priorities. |
| `src/ledger.py` | Persists the transaction history and cycle outputs. |

## Installation

### Prerequisites

- Python 3.12+
- uv recommended
- Cairo for SVG to PNG rendering

### Setup

```powershell
uv sync
copy .env.example .env
```

Set `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` in `.env`.

### Run

```powershell
uv run python main.py "a full body bunny girl"
```

Optional cycle count:

```powershell
uv run python main.py "a modern house with gardens" --cycles 12
```

## Testing

The regression tests target resolver and relationship failures that caused detached vector art:

```powershell
python -m unittest discover -s tests
```

In this workspace, the local venv may need to be repaired if its Python launcher points to a missing uv-managed interpreter.

## Output

Each run creates a timestamped folder under `output/`. Cycle artifacts include clean SVG/PNG, debug SVG/PNG, and a `ledger.json` containing scripts, resolved state, violations, critiques, and repair priorities.

## License

MIT
