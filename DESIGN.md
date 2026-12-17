# jigaz design notes

These design notes explain why jigaz keeps its vacuum fix report sorted, small and free of runtime dependencies.

Scope: vacuum fix for SQL statements, nothing else.

- Deterministic output: findings are sorted before printing.
- No network access and no dependencies.
- Comments can hide parts of a statement from naive splitters, so the parser treats that case explicitly.
