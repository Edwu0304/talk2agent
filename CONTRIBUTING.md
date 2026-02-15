# Contributing

## Dev Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Style

- Keep changes Windows-friendly (paths, line endings, terminal paste behavior).
- Avoid adding large binaries or model files to the repo.

