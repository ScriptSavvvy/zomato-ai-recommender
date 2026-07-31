# Deployment Guide: Zomato AI Restaurant Recommender

This guide explains how to install, configure, run, test, and operate the project locally. The current implemented surfaces are the CLI and a Streamlit demo. FastAPI is documented as a future deployment option.

## 1. Runtime Requirements

- Python 3.11 or newer
- Network access for the first Hugging Face dataset download
- Optional OpenAI API key for LLM ranking
- Disk space for local Hugging Face cache and `.cache/zomato_cleaned.json`

## 2. Local Setup

```powershell
cd D:\NEXTLEAP\ZOMATO
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

For editable installation and the console command:

```powershell
pip install -e .[dev]
```

## 3. Configuration

Edit `.env` as needed.

| Variable | Purpose |
| --- | --- |
| `LLM_PROVIDER` | Selects `openai`, `groq`, or `gemini`. |
| `OPENAI_API_KEY` | Enables OpenAI ranking. Leave empty for deterministic fallback mode. |
| `OPENAI_MODEL` | Model name used by the OpenAI client. |
| `GROQ_API_KEY` | Enables Groq ranking through the OpenAI-compatible API. |
| `GROQ_MODEL` | Groq model name. |
| `GEMINI_API_KEY` | Enables Gemini ranking through the OpenAI-compatible API. |
| `GEMINI_MODEL` | Gemini model name. |
| `DATASET_NAME` | Hugging Face dataset identifier. |
| `CACHE_PATH` | Local normalized JSON cache path. |
| `MAX_LLM_CANDIDATES` | Candidate limit for LLM prompts. |
| `DEFAULT_RESULT_COUNT` | Default CLI result count. |
| `LLM_TIMEOUT_SECONDS` | LLM timeout. |
| `LOG_LEVEL` | Default log level. |

Never commit `.env` or API keys.

## 4. Prepare the Dataset Cache

Create or refresh the normalized local cache:

```powershell
$env:PYTHONPATH='src'
python -c "from zomato_recommender.data.ingestion import load_restaurants; print(len(load_restaurants(use_cache=True)))"
```

Expected local cache:

```text
D:\NEXTLEAP\ZOMATO\.cache\zomato_cleaned.json
```

The cache is generated and ignored by Git.

## 5. Run the CLI

Module mode:

```powershell
$env:PYTHONPATH='src'
python -m zomato_recommender.app --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

Console script mode after editable install:

```powershell
zomato-recommender --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

Interactive mode:

```powershell
$env:PYTHONPATH='src'
python -m zomato_recommender.app
```

Verbose diagnostics:

```powershell
$env:PYTHONPATH='src'
python -m zomato_recommender.app --verbose --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

## 6. Run the Streamlit Demo

```powershell
$env:PYTHONPATH='src'
streamlit run src/zomato_recommender/presentation/streamlit_app.py
```

Default local URL:

```text
http://localhost:8501
```

## 7. Test Before Release

```powershell
$env:PYTHONPATH='src'
pytest
python -m compileall -q src tests
```

Expected result:

```text
44 passed
```

## 8. Operational Checks

Before sharing or deploying:

- Confirm dependencies install successfully.
- Confirm `.env.example` documents all configuration values.
- Confirm the cache can be generated from the Hugging Face dataset.
- Confirm CLI returns recommendations for a normal query.
- Confirm Streamlit starts and renders the preference controls.
- Confirm CLI returns a clear no-result response for impossible preferences.
- Confirm no API keys are logged.
- Confirm `--verbose` logs data loading, filtering, relaxation, and fallback events.

## 9. Fallback Behavior

The system remains usable when:

- `OPENAI_API_KEY` is missing
- the LLM request fails
- the LLM returns invalid JSON
- the LLM hallucinates restaurant IDs
- strict filters return no candidates

In these cases, the recommendation engine uses deterministic filtering, scoring, and explanations.

## 10. Deployment Options

### 10.1 Local CLI

Best for the current project state.

- Install dependencies.
- Generate cache.
- Run `python -m zomato_recommender.app` or `zomato-recommender`.

### 10.2 Streamlit Demo

The Streamlit demo is implemented and can be run locally. For hosted deployment, configure environment variables in the hosting provider and make sure the dataset cache can be generated or persisted.

### 10.3 FastAPI Future Option

Add `fastapi` and `uvicorn` to dependencies and implement `src/zomato_recommender/presentation/api.py`.

Recommended endpoints:

- `GET /health`
- `POST /recommendations`
- `GET /metadata/locations`
- `GET /metadata/cuisines`

Production concerns:

- preload normalized cache at startup
- add request size limits
- add rate limiting
- avoid logging full free-text preferences
- add monitoring for latency, errors, and fallback rate

## 11. Known Limitations

- CLI and Streamlit are implemented; FastAPI is not implemented yet.
- Restaurant availability and live Zomato data are not included.
- Additional preferences depend on fields available in the dataset.
- Location matching is text-based, not coordinate-based.
- The generated cache can be large.
- LLM quality depends on the configured model and available candidate data.

## 12. Release Checklist

- `pytest` passes.
- `python -m compileall -q src tests` passes.
- README setup works from a fresh clone.
- `.env.example` is current.
- `.cache/` and `.env` are ignored by Git.
- Sample CLI command returns recommendations.
- Streamlit demo starts locally.
- No secrets are committed.
