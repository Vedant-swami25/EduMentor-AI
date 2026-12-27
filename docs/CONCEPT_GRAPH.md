# EduMentorAI — Concept Graph Engine (Phase 5)

**Module:** `backend/app/ai/intelligence/concept_graph.py`  
**Tables:** `concepts`, `concept_prerequisites`, `concept_relationships` (CBSE, ICSE, State Board — never `CISCE`).

## 1. Graph Model

Reads directly from the centralized Phase 1 curriculum hierarchy (`Subject → Chapter → Topic → Concept`) plus two edge tables:
- `concept_prerequisites` (strict prerequisite DAG edges)
- `concept_relationships` (typed weighted edges: `prerequisite`, `sub_concept`, `related`)

## 2. Operations

- `load_graph(subject_codes)` — loads nodes and attaches `prerequisites`, `dependents`, and `related` lists cleanly with zero duplicated concept rows.
- `get_all_prerequisites(nodes, concept_id)` — cycle-safe BFS upstream traversal returning transitive prerequisites.
- `topological_order(nodes)` — Kahn's algorithm ensuring prerequisites always precede dependent concepts (gracefully handles any legacy cycles).
- `serialize_graph()` — JSON payload powering `/api/v1/concepts/graph`.
- `get_concept_detail(concept_id)` — concept metadata + direct & upstream prerequisite chain for `/api/v1/concepts/{concept_id}`.

## 3. Example Progression

`Ratio → Percentage → Profit and Loss → Discount → Simple Interest`

The architecture supports any board, class (1–12), or subject — nothing is hardcoded to a single example.
