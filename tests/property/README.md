# Property tests for pipen-board

These tests encode general invariants restored by historical bug fixes in pipen-board: logging filter safety, plugin event/reports contracts, CLI argument and reloader behavior, data-manager config/preset/process lifecycle, job-tree APIs, and runtime endpoint guards.

Run from the worktree root:

```
/home/pwwang/github/pipen-board/.venv/bin/python -m pytest tests/property -p no:cacheprovider -o addopts="" -q
```

Tests use pytest and hypothesis with `@settings(max_examples=50, deadline=None, database=None)` (file/process-heavy tests reduce `max_examples` and suppress the function-scoped-fixture health check for pytest fixtures). Tests are offline, deterministic, avoid sleeps/network, and place temporary files only under pytest's `tmp_path`.
