# Contributing

1. Use Python 3.12+ and uv.
2. Run `uv sync --all-groups`, `uv run ruff check .`, `uv run mypy src`, and `uv run pytest`.
3. Keep tests offline by default; live checks require explicit `RUN_LIVE_TESTS=1` and provider quotas.
4. Preserve source provenance, privacy, and license constraints. Never include credentials, provider response dumps, or non-public review data.
5. Describe test evidence and any unverified behavior in the pull request.

Small, focused changes are easiest to review. By submitting original work you agree it is licensed under Apache-2.0.
