# Zomato AI Restaurant Recommender

An AI-powered restaurant recommendation prototype inspired by Zomato. The system combines structured filtering over a real restaurant dataset with LLM-generated ranking and explanations when an OpenAI API key is configured.

## Current Status

Phase 6 is complete. The project includes:

- dataset ingestion and normalization from Hugging Face
- local normalized JSON cache support
- deterministic filtering, scoring, and filter relaxation
- grounded LLM prompt generation and response validation
- deterministic fallback when the LLM is unavailable
- CLI interface
- Streamlit demo interface
- FastAPI service interface
- FastAPI-served desktop web interface
- fixture-backed tests
- lifecycle logging and configuration validation
- setup, run, test, and deployment documentation

## Project Structure

```text
docs/
  architecture.md
  deployment.md
  edge-case.md
  implementation-plan.md
  problemStatement.md
src/
  zomato_recommender/
    app.py
    config.py
    models.py
    observability.py
    data/
      ingestion.py
      normalization.py
      repository.py
    presentation/
      api.py
      cli.py
      streamlit_app.py
    recommendation/
      engine.py
      filtering.py
      llm_client.py
      prompt_builder.py
      scoring.py
tests/
  fixtures/
    restaurants_sample.json
  test_api.py
  test_cli.py
  test_config.py
  test_engine.py
  test_filtering.py
  test_ingestion_repository.py
  test_integration.py
  test_normalization.py
  test_observability.py
  test_prompt_builder.py
  test_scoring.py
  test_streamlit_app.py
.env.example
pyproject.toml
requirements.txt
```

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

For editable package installation with the `zomato-recommender` console command:

```powershell
pip install -e .[dev]
```

Copy the sample environment file:

```powershell
copy .env.example .env
```

## Environment Variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `LLM_PROVIDER` | No | `openai` | LLM provider: `openai`, `groq`, or `gemini`. |
| `OPENAI_API_KEY` | No | empty | Enables OpenAI ranking when `LLM_PROVIDER=openai`. |
| `OPENAI_MODEL` | No | `gpt-4.1-mini` | OpenAI model used by the LLM client. |
| `GROQ_API_KEY` | No | empty | Enables Groq ranking when `LLM_PROVIDER=groq`. |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Groq model used by the OpenAI-compatible client. |
| `GEMINI_API_KEY` | No | empty | Enables Gemini ranking when `LLM_PROVIDER=gemini`. |
| `GEMINI_MODEL` | No | `gemini-3.6-flash` | Gemini model used by the OpenAI-compatible client. |
| `DATASET_NAME` | No | `ManikaSaini/zomato-restaurant-recommendation` | Hugging Face dataset name. |
| `CACHE_PATH` | No | `.cache/zomato_cleaned.json` | Local normalized restaurant cache path. |
| `MAX_LLM_CANDIDATES` | No | `15` | Maximum filtered candidates sent to the LLM. |
| `DEFAULT_RESULT_COUNT` | No | `5` | Default number of recommendations shown by the CLI. |
| `LLM_TIMEOUT_SECONDS` | No | `30` | LLM request timeout. |
| `LOG_LEVEL` | No | `WARNING` | Logging level for normal runs. Use `DEBUG` or CLI `--verbose` for diagnostics. |

Provider API keys are optional. Without the active provider key, the app still works using deterministic ranking and fallback explanations.

## Prepare Data

The first data load downloads the Hugging Face dataset and creates a normalized project cache.

```powershell
$env:PYTHONPATH='src'
python -c "from zomato_recommender.data.ingestion import load_restaurants; print(len(load_restaurants(use_cache=True)))"
```

The normalized cache is written to:

```text
.cache/zomato_cleaned.json
```

The `.cache/` directory is intentionally ignored by Git because the normalized dataset is large and generated.

## Run

Run with module syntax:

```powershell
$env:PYTHONPATH='src'
python -m zomato_recommender.app --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

Run interactively:

```powershell
$env:PYTHONPATH='src'
python -m zomato_recommender.app
```

Run with verbose logs:

```powershell
$env:PYTHONPATH='src'
python -m zomato_recommender.app --verbose --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

If installed with `pip install -e .[dev]`, use the console command:

```powershell
zomato-recommender --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

Run the Streamlit demo:

```powershell
$env:PYTHONPATH='src'
streamlit run src/zomato_recommender/presentation/streamlit_app.py
```

Run the FastAPI service:

```powershell
$env:PYTHONPATH='src'
uvicorn zomato_recommender.presentation.api:app --reload
```

Desktop web UI:

```text
http://localhost:8000/
```

API docs:

```text
http://localhost:8000/docs
```

## Sample Inputs

```powershell
python -m zomato_recommender.app --location Bangalore --budget medium --cuisine Italian --minimum-rating 4 --results 3
```

```powershell
python -m zomato_recommender.app --location Delhi --budget low --cuisine Chinese --preferences "quick service" --results 3
```

```powershell
python -m zomato_recommender.app --location Mumbai --budget high --preferences "date night" --results 5
```

## Sample Output

```text
Loading restaurant data...

Recommendations
---------------
Note: AI ranking is unavailable; using deterministic ranking.

AI explanations are unavailable right now, so these results are ranked using structured restaurant data.

1. Example Restaurant
   Location: Bangalore
   Cuisine: Italian, Cafe
   Rating: 4.3 | Cost for two: 900
   Why: Example Restaurant is a strong candidate for the cuisine, budget, rating because it has exact location match, exact cuisine match, rating fit, budget fit.
```

When no exact match exists, the CLI displays a filter relaxation note.

## Streamlit Demo

The Streamlit UI provides sidebar controls for location, budget, cuisine, minimum rating, result count, and additional preferences. It uses the same recommendation engine as the CLI and shows visible notes when filters are relaxed or deterministic fallback is used.

## FastAPI Service

The FastAPI service exposes:

- `GET /health`
- `POST /recommendations`
- `GET /metadata/locations`
- `GET /metadata/cuisines`

Example request:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/recommendations -ContentType 'application/json' -Body '{"location":"Bangalore","budget":"medium","cuisines":["Italian"],"minimum_rating":4,"result_count":3}'
```

## Test

```powershell
$env:PYTHONPATH='src'
pytest
```

The suite includes unit tests, fixture-backed integration tests, fallback behavior tests, prompt validation tests, and observability tests.

## Deployment

See [docs/deployment.md](docs/deployment.md) for local deployment, cache preparation, environment setup, operational checks, and future API/Streamlit deployment options.

## Known Limitations

- The implemented interfaces are CLI, Streamlit, and FastAPI.
- Live ordering, delivery status, payments, and real-time availability are out of scope.
- Distance ranking is unavailable unless the dataset provides reliable coordinates.
- Additional preferences are matched only against available structured fields and tags.
- Without `OPENAI_API_KEY`, recommendations use deterministic fallback explanations.
- The normalized cache is generated locally and is not committed to Git.

## Future Improvements

- Add richer web UI polish and deployment hosting.
- Add vector search for semantic preference matching.
- Add user profiles and personalization.
- Add review sentiment analysis.
- Add scheduled dataset refresh.
- Add production storage such as PostgreSQL or a search index.

## Documentation

- [Problem Statement](docs/problemStatement.md)
- [Architecture](docs/architecture.md)
- [Implementation Plan](docs/implementation-plan.md)
- [Edge Cases](docs/edge-case.md)
- [Deployment Guide](docs/deployment.md)
