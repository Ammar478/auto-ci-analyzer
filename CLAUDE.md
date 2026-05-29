# auto-ci-analyzer

Python tool that fetches GitLab CI pipeline configs and analyzes them with LLMs (OpenAI / Ollama).

## Project Layout

```
src/
  analyze_pipeline.py       # OpenAI-backed analysis
  analyze_pipeline_ollama.py # Ollama-backed analysis
  discover_projects.py       # GitLab project discovery
  analysis/                  # analysis helpers
  configs/                   # per-project CI config cache
configs/                     # global config files
outputs/                     # analysis output JSON
logs/                        # run logs
analysis/                    # aggregated analysis artifacts
```

## Environment

Requires `.env` with:
- `GITLAB_API_URL` — GitLab instance API base URL
- `GITLAB_TOKEN` — private token with read_api scope
- `OPENAI_API_KEY` — for OpenAI variant
- `VERIFY_SSL` — `true`/`false` (default true)

## Commands

```bash
# Install deps
pip install -r requirements.txt

# Run OpenAI analysis
python src/analyze_pipeline.py

# Run Ollama analysis
python src/analyze_pipeline_ollama.py

# Discover GitLab projects
python src/discover_projects.py
```

## Conventions

- Python 3.10+
- `python-dotenv` for env loading
- `tenacity` for retry logic on API calls
- Output JSON to `outputs/`, logs to `logs/`
- Never commit `.env` or files in `outputs/` / `logs/`

## Key Patterns

- GitLab API calls use `PRIVATE-TOKEN` header
- SSL verification controlled by `VERIFY_SSL` env var
- LLM responses parsed as structured JSON when possible
