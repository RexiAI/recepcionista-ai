# AC-013 (Task 4): Ruff target py311

## AC-013-14 — target raised
Given `pyproject.toml`
When `[tool.ruff]` is read
Then `target-version = "py311"`

## AC-013-15 — lint and format clean
Given the repository
When `uv run ruff check .` and `uv run ruff format --check .` run
Then both exit 0

## AC-013-16 — str enums not converted
Given the ruff config
When the `ignore` list is read
Then it contains `UP042` with a comment referencing spec 013
