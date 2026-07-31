# Architecture: AI-Powered Restaurant Recommendation System

This document defines a detailed architecture for building the AI-powered restaurant recommendation system described in [`docs/problemStatement.md`](./problemStatement.md). The application is inspired by a Zomato-style recommendation flow: users provide preferences, the system filters real restaurant data, and an LLM generates ranked, human-friendly recommendations.

## 1. Goals and Scope

### 1.1 Primary Goals

- Load and preprocess the Zomato restaurant dataset from Hugging Face.
- Collect user preferences such as location, budget, cuisine, rating, and free-text needs.
- Filter restaurant records deterministically before invoking the LLM.
- Use an LLM to rank candidates and explain why each restaurant fits.
- Display clear top recommendations with name, cuisine, rating, estimated cost, and explanation.

### 1.2 Non-Goals for the Initial Version

- Real-time restaurant availability.
- Live order placement, delivery tracking, or payment processing.
- User accounts, saved favorites, or long-term personalization.
- Real-time location distance calculations unless location coordinates exist in the dataset.
- Review scraping from Zomato or other external websites.

### 1.3 Quality Attributes

- **Modular:** data loading, filtering, prompting, LLM calls, and display should be independently testable.
- **Deterministic before AI:** structured filters should reduce noise before the LLM ranks results.
- **Explainable:** every recommendation should include a concise reason tied to user preferences.
- **Resilient:** the app should still return structured recommendations if the LLM call fails.
- **Configurable:** model name, candidate count, dataset path, and thresholds should be adjustable through configuration.

## 2. Recommended Technology Stack

The project can be implemented as a Python application because the workflow is data-heavy and benefits from Python's dataset, validation, and LLM ecosystem.

| Layer | Recommended Choice | Purpose |
| --- | --- | --- |
| Language | Python 3.11+ | Data processing and service implementation |
| Dataset access | `datasets` | Load the Hugging Face dataset |
| Data processing | `pandas` | Clean, normalize, and filter restaurant records |
| API framework | FastAPI | Optional web/API interface |
| Validation | Pydantic | Request and response schemas |
| LLM provider | OpenAI API or compatible SDK | Ranking and explanation generation |
| Configuration | `.env` + settings module | API keys, model name, candidate limits |
| Testing | pytest | Unit and integration tests |
| UI option | Streamlit or simple web frontend | Fast user-facing prototype |

For a first implementation, a CLI or Streamlit interface is enough. FastAPI can be added when the recommendation service needs to be consumed by a frontend or another application.

## 3. High-Level System Architecture

```text
User
  |
  v
User Interface / API Layer
  |
  v
Preference Validation
  |
  v
Candidate Retrieval and Filtering
  |
  v
Prompt Builder
  |
  v
LLM Recommendation Engine
  |
  v
Response Parser and Guardrails
  |
  v
Recommendation Display
```

The system uses a two-stage recommendation approach:

1. **Structured candidate selection:** filter and score restaurants using reliable dataset fields.
2. **LLM ranking and explanation:** ask the model to rank a small candidate set and generate helpful reasoning.

This avoids sending the full dataset to the model and keeps recommendations grounded in real records.

## 4. Component Architecture

### 4.1 Data Ingestion Service

**Purpose:** Load the Zomato dataset, clean important fields, and expose normalized restaurant records.

**Input:**

- Hugging Face dataset: `ManikaSaini/zomato-restaurant-recommendation`
- Optional local cache file for faster repeated startup

**Responsibilities:**

- Download or load the dataset.
- Inspect available columns and map them to the internal data model.
- Normalize restaurant names, locations, cuisines, ratings, and cost fields.
- Convert textual ratings and costs into comparable numeric values.
- Split multi-cuisine fields into searchable cuisine lists.
- Remove duplicate or unusable rows.
- Save a cleaned local cache if desired.

**Output:**

- A list or dataframe of normalized `Restaurant` records.

**Implementation notes:**

- Keep raw dataset access separate from normalization.
- Store the cleaned dataset in memory for a small prototype.
- For larger deployments, persist cleaned records in SQLite, PostgreSQL, or a search index.

### 4.2 Preference Collection Module

**Purpose:** Convert user input into a validated, structured query.

**Supported preferences:**

- `location`: city or locality, such as Delhi, Bangalore, Mumbai, or a neighborhood.
- `budget`: low, medium, high, or a numeric maximum.
- `cuisine`: one or more cuisine names.
- `minimum_rating`: numeric threshold.
- `additional_preferences`: free text such as "family-friendly", "quick service", "date night", or "vegetarian".

**Responsibilities:**

- Validate required fields.
- Normalize casing and whitespace.
- Convert budget labels into numeric cost ranges.
- Convert single cuisine input into a list.
- Apply sensible defaults, such as minimum rating `0` when omitted.

### 4.3 Candidate Filtering and Scoring Layer

**Purpose:** Narrow the dataset to a compact set of relevant restaurants before using the LLM.

**Filtering steps:**

1. Filter by location using exact, partial, or fuzzy matching.
2. Filter by minimum rating.
3. Filter by cuisine match if cuisine is provided.
4. Filter by budget range.
5. Apply soft matching for additional preferences where dataset tags are available.

**Scoring strategy:**

Each candidate should receive a deterministic score before the LLM step. Example scoring:

| Signal | Example Weight |
| --- | ---: |
| Location match | 30 |
| Cuisine match | 25 |
| Rating strength | 20 |
| Budget fit | 15 |
| Additional preference match | 10 |

The score is used to select the top candidate set, such as the top 10 to 20 restaurants, for the prompt.

**Fallback behavior:**

- If strict filters return no results, relax filters in this order:
  1. additional preferences
  2. cuisine
  3. budget
  4. minimum rating
- Always tell the user when filters were relaxed.

### 4.4 Prompt Builder

**Purpose:** Convert user preferences and candidate restaurant data into a compact, grounded LLM prompt.

**Prompt requirements:**

- Include only filtered candidate restaurants, not the full dataset.
- Include structured facts for each restaurant.
- Ask the model to rank restaurants based only on provided data.
- Require a machine-readable response format, preferably JSON.
- Instruct the model not to invent unavailable fields.

**Recommended prompt structure:**

```text
You are a restaurant recommendation assistant.

User preferences:
- Location: {location}
- Budget: {budget}
- Cuisine: {cuisine}
- Minimum rating: {minimum_rating}
- Additional preferences: {additional_preferences}

Candidate restaurants:
[
  {
    "id": "restaurant_1",
    "name": "...",
    "location": "...",
    "cuisines": ["...", "..."],
    "rating": 4.2,
    "average_cost": 800,
    "metadata": "..."
  }
]

Task:
- Rank the best 3 to 5 restaurants.
- Explain why each matches the user preferences.
- Use only the candidate data.
- Return valid JSON using the required schema.
```

### 4.5 Recommendation Engine

**Purpose:** Call the LLM, receive ranked recommendations, validate the response, and return display-ready results.

**Responsibilities:**

- Build the final prompt through the prompt builder.
- Call the configured LLM provider.
- Request structured JSON output if supported by the provider.
- Parse and validate model output.
- Cross-check returned restaurant IDs against the candidate list.
- Fall back to deterministic ranking if the LLM response is invalid or unavailable.

**Recommended response schema:**

```json
{
  "recommendations": [
    {
      "restaurant_id": "restaurant_1",
      "rank": 1,
      "name": "Restaurant Name",
      "cuisine": "Italian",
      "rating": 4.3,
      "estimated_cost": 900,
      "explanation": "Matches the requested cuisine, budget, and rating."
    }
  ],
  "summary": "Short summary of the best overall option."
}
```

### 4.6 Output Display Layer

**Purpose:** Present recommendations in a clear format.

**Display fields:**

- Rank
- Restaurant name
- Cuisine or cuisines
- Rating
- Estimated cost
- Location
- AI-generated explanation
- Optional summary of why the top result is best

**Interface options:**

- CLI table for simplest implementation.
- Streamlit app for quick interactive use.
- FastAPI endpoint for API consumers.
- Web frontend for a polished product experience.

## 5. Data Model

### 5.1 Restaurant Model

```python
class Restaurant(BaseModel):
    id: str
    name: str
    location: str
    cuisines: list[str]
    average_cost: float | None = None
    rating: float | None = None
    votes: int | None = None
    restaurant_type: str | None = None
    tags: list[str] = []
    raw: dict = {}
```

### 5.2 User Preference Model

```python
class UserPreferences(BaseModel):
    location: str
    budget: str | None = None
    max_cost: float | None = None
    cuisines: list[str] = []
    minimum_rating: float = 0
    additional_preferences: str | None = None
    result_count: int = 5
```

### 5.3 Recommendation Model

```python
class Recommendation(BaseModel):
    restaurant_id: str
    rank: int
    name: str
    cuisine: str
    rating: float | None
    estimated_cost: float | None
    location: str
    explanation: str
```

## 6. Suggested Project Structure

```text
ZOMATO/
  docs/
    problemStatement.md
    architecture.md
  src/
    zomato_recommender/
      __init__.py
      app.py
      config.py
      models.py
      data/
        ingestion.py
        normalization.py
        repository.py
      recommendation/
        filtering.py
        scoring.py
        prompt_builder.py
        llm_client.py
        engine.py
      presentation/
        cli.py
        api.py
  tests/
    test_normalization.py
    test_filtering.py
    test_prompt_builder.py
    test_engine.py
  .env.example
  requirements.txt
  README.md
```

## 7. Runtime Flow

### 7.1 Startup

1. Load application settings.
2. Load the dataset from cache if available.
3. If cache is unavailable, download from Hugging Face.
4. Normalize dataset records.
5. Keep cleaned records available through a repository interface.

### 7.2 Recommendation Request

1. Receive user preferences.
2. Validate and normalize preferences.
3. Filter candidates using structured fields.
4. Score and sort candidates.
5. Select the top `N` candidates for the LLM.
6. Build a grounded prompt.
7. Call the LLM.
8. Validate and enrich LLM output.
9. Return top recommendations.

### 7.3 LLM Failure Flow

1. Detect timeout, API error, invalid JSON, or hallucinated restaurant IDs.
2. Log the failure.
3. Return deterministic top candidates using the scoring layer.
4. Add a user-visible note that AI explanations are unavailable or limited.

## 8. API Design

If implemented with FastAPI, expose a single primary endpoint first.

### 8.1 `POST /recommendations`

**Request:**

```json
{
  "location": "Bangalore",
  "budget": "medium",
  "cuisines": ["Italian"],
  "minimum_rating": 4.0,
  "additional_preferences": "family-friendly and quick service",
  "result_count": 5
}
```

**Response:**

```json
{
  "recommendations": [
    {
      "rank": 1,
      "name": "Example Restaurant",
      "cuisine": "Italian",
      "rating": 4.3,
      "estimated_cost": 900,
      "location": "Bangalore",
      "explanation": "This is a strong fit because it matches the cuisine, budget, and rating preference."
    }
  ],
  "summary": "These options best match the requested cuisine and budget.",
  "filters_relaxed": false
}
```

### 8.2 Optional Supporting Endpoints

- `GET /health`: confirms the service is running.
- `GET /metadata/locations`: returns known locations from the dataset.
- `GET /metadata/cuisines`: returns known cuisines from the dataset.

## 9. Configuration

Use environment variables for deploy-specific configuration.

```text
OPENAI_API_KEY=
OPENAI_MODEL=
DATASET_NAME=ManikaSaini/zomato-restaurant-recommendation
CACHE_PATH=.cache/zomato_cleaned.parquet
MAX_LLM_CANDIDATES=15
DEFAULT_RESULT_COUNT=5
LLM_TIMEOUT_SECONDS=30
```

The application should fail fast if required configuration is missing for LLM mode, but it should still support deterministic recommendation mode without an API key.

## 10. Data Normalization Details

### 10.1 Location

- Convert to lowercase for matching.
- Preserve original display value.
- Support partial locality matches where possible.

### 10.2 Cuisine

- Split comma-separated cuisine values.
- Trim whitespace.
- Store both normalized and display forms.
- Support case-insensitive matching.

### 10.3 Rating

- Convert values like `"4.1/5"` or `"4.1"` into `4.1`.
- Treat missing, invalid, or placeholder ratings as `None`.
- Do not rank missing ratings above known ratings.

### 10.4 Cost

- Remove currency symbols and commas.
- Convert textual values to numeric average cost where possible.
- Map budget labels to ranges:
  - `low`: up to 500
  - `medium`: 501 to 1500
  - `high`: above 1500

These thresholds can be adjusted after inspecting the dataset distribution.

## 11. Ranking Strategy

The deterministic score should be transparent and easy to test.

```text
score =
  location_score +
  cuisine_score +
  rating_score +
  budget_score +
  preference_score
```

Recommended behavior:

- Exact city/locality match should rank highest.
- Cuisine match should be strong but not eliminate all fallback options unless required.
- Higher-rated restaurants should rank above lower-rated restaurants within the same match quality.
- Restaurants outside the requested budget should be penalized.
- Additional preferences should affect ranking only when the dataset has relevant text fields.

The LLM should be asked to rank the already-selected candidates, not to discover candidates from memory.

## 12. Guardrails

LLM output must be treated as untrusted until validated.

Guardrails:

- Accept only restaurants that exist in the candidate set.
- Reject hallucinated names or IDs.
- Require explanations to be non-empty.
- Limit explanations to a concise length.
- Do not allow the model to invent ratings, costs, addresses, or availability.
- If the model returns invalid JSON, retry once with a repair prompt or use deterministic fallback.

## 13. Observability

For development and debugging, log:

- dataset load source and row count
- number of rows after cleaning
- user preference payload
- candidate count before and after each filter
- whether filters were relaxed
- LLM latency and success/failure
- fallback usage

Avoid logging sensitive API keys or full user free-text if it may contain personal information.

## 14. Testing Strategy

### 14.1 Unit Tests

- Dataset column mapping and normalization.
- Rating parsing.
- Cost parsing.
- Cuisine splitting.
- Budget range conversion.
- Location and cuisine matching.
- Candidate scoring.
- Prompt generation.
- LLM response parsing and validation.

### 14.2 Integration Tests

- Load a small fixture dataset and return recommendations.
- Verify empty-result fallback behavior.
- Verify deterministic fallback when the LLM client fails.
- Verify API response schema if FastAPI is used.

### 14.3 Manual Test Scenarios

- "Bangalore, Italian, medium budget, rating 4+"
- "Delhi, Chinese, low budget, quick service"
- "Mumbai, high budget, date night"
- Unknown location with relaxed fallback
- Valid location with impossible rating threshold

## 15. Security and Privacy

- Store API keys in environment variables, never in source control.
- Send only necessary candidate data to the LLM.
- Avoid sending raw dataset rows if they include irrelevant or sensitive fields.
- Validate all API input with Pydantic.
- Add request size limits for free-text preferences if exposed as an API.

## 16. Deployment Options

### 16.1 Local Prototype

- CLI or Streamlit app.
- In-memory dataset.
- `.env` file for model settings.

### 16.2 API Service

- FastAPI app served by Uvicorn.
- Preload cleaned dataset at startup.
- Docker container for portability.
- Optional Redis or file cache for dataset preprocessing.

### 16.3 Production-Oriented Extension

- PostgreSQL or search index for restaurant records.
- Background job for dataset refresh.
- API rate limiting.
- LLM response caching for repeated requests.
- Monitoring for latency and errors.

## 17. Implementation Phases

### Phase 1: Data and Deterministic Recommendations

- Load the Hugging Face dataset.
- Normalize restaurant records.
- Implement user preference schema.
- Implement filtering and scoring.
- Return top restaurants without LLM explanations.

### Phase 2: LLM Ranking and Explanation

- Add prompt builder.
- Add LLM client wrapper.
- Request structured JSON output.
- Validate model recommendations against candidates.
- Add deterministic fallback.

### Phase 3: User Interface

- Add CLI, Streamlit, or FastAPI interface.
- Format recommendations clearly.
- Add metadata helpers for available locations and cuisines.

### Phase 4: Hardening

- Add tests.
- Add logging.
- Add cache support.
- Improve filter relaxation and ranking weights.
- Add deployment instructions.

## 18. Key Design Decisions

- Use structured filtering before the LLM to reduce hallucination and cost.
- Keep the LLM grounded by providing only candidate restaurants from the dataset.
- Use strict response validation before displaying AI-generated output.
- Separate filtering from explanation so the system can still work without an LLM.
- Keep data normalization independent from dataset access so column mappings can evolve.

## 19. Open Questions

- What exact columns are available in the Hugging Face dataset after loading?
- Should the first interface be CLI, Streamlit, FastAPI, or a web frontend?
- Should budget thresholds be fixed or learned from dataset percentiles?
- Should recommendations prioritize locality match over cuisine match when both cannot be satisfied?
- Which LLM provider and model should be used for the first implementation?

## 20. Summary

The recommended architecture is a modular recommendation pipeline that combines deterministic filtering with LLM-based ranking and explanations. The deterministic layer keeps results grounded in the real Zomato dataset, while the LLM layer makes the output more personalized and user-friendly. This design is simple enough for a prototype and structured enough to evolve into an API-backed recommendation service.
