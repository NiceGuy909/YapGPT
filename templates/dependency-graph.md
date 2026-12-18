# Dependency Graph

Edges run from prerequisite (`parent`) to dependent (`concept`). Only `mandatory` edges are ordered automatically by `knowledge prerequisites`. `conditional` edges need a concrete `condition`; `helpful` edges are never auto-included.

```json learning-data
{
  "schema": "dependency-graph/v1",
  "nodes": [],
  "edges": []
}
```
