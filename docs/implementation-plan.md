# Implementation Plan: AI-Powered Restaurant Recommendation System

This plan breaks the project into practical implementation phases based on [`docs/problemStatement.md`](./problemStatement.md) and [`docs/architecture.md`](./architecture.md). The goal is to build a Zomato-style restaurant recommendation system that combines structured dataset filtering with LLM-generated ranking and explanations.

## 1. Implementation Strategy

The project should be built in layers:

1. Establish the project foundation.
2. Load and normalize restaurant data.
3. Build deterministic filtering and scoring.
4. Add LLM ranking and explanation generation.
5. Add a user-facing interface.
6. Add tests, observability, and deployment readiness.

This order keeps the core recommendation logic usable even before the LLM integration is added.

## 2. Phase Overview

| Phase | Name | Main Outcome |
| --- | --- | --- |
| Phase 0 | Project Setup | Working Python project structure and configuration |
| Phase 1 | Data Ingestion | Clean restaurant records loaded from the Zomato dataset |
| Phase 2 | Preference and Filtering Engine | Deterministic restaurant candidates based on user preferences |
| Phase 3 | LLM Recommendation Engine | AI-ranked recommendations with explanations |
| Phase 4 | User Interface / API | Usable CLI, Streamlit app, or FastAPI endpoint |
| Phase 5 | Testing and Hardening | Reliable behavior across expected and edge-case flows |
| Phase 6 | Documentation and Deployment | Clear setup, run, and deployment instructions |

## 3. Phase 0: Project Setup

### Objective

Create the base project structure, dependency files, and configuration needed to build the system cleanly.

### Tasks

- Create the recommended source directory structure.
- Add Python package initialization files.
- Add dependency file with core libraries.
- Add `.env.example` for runtime configuration.
- Add basic application settings module.
- Add a minimal README with setup commands.
- Decide the first runnable interface:
  - CLI for fastest implementation.
  - Streamlit for simple interactive UI.
  - FastAPI for API-first implementation.

### Suggested Files

```text
src/
  zomato_recommender/
    __init__.py
    config.py
    models.py
    app.py
tests/
requirements.txt
.env.example
README.md
```

### Dependencies

```text
datasets
pandas
pydantic
python-dotenv
openai
pytest
```

Add `fastapi`, `uvicorn`, or `streamlit` only if that interface is selected.

### Deliverables

- Importable Python package.
- Config module that reads environment variables.
- Basic command or app entry point.
- Dependency list.

### Acceptance Criteria

- Project dependencies can be installed successfully.
- `src/zomato_recommender` can be imported.
- Configuration loads defaults without crashing.
- `.env.example` documents required environment values.

## 4. Phase 1: Data Ingestion and Normalization

### Objective

Load the Hugging Face Zomato dataset and convert raw records into a consistent internal restaurant model.

### Tasks

- Load dataset `ManikaSaini/zomato-restaurant-recommendation` using the `datasets` library.
- Inspect raw columns and map available fields to the internal model.
- Implement normalization helpers for:
  - restaurant name
  - location
  - cuisines
  - rating
  - average cost
  - votes or review count, if available
  - tags or restaurant metadata, if available
- Remove duplicate or unusable rows.
- Add optional local cache for cleaned data.
- Expose records through a repository layer.

### Suggested Files

```text
src/zomato_recommender/data/
  __init__.py
  ingestion.py
  normalization.py
  repository.py
```

### Data Contracts

Use the `Restaurant` model defined in the architecture:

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

### Deliverables

- Dataset loading function.
- Field mapping from raw dataset columns to internal fields.
- Normalized restaurant records.
- Repository method to return all restaurants.
- Repository methods to list known locations and cuisines.

### Acceptance Criteria

- Dataset loads from Hugging Face or local cache.
- Normalized records include name, location, cuisine, rating, and cost where available.
- Invalid ratings and costs are handled without crashing.
- Duplicate records are reduced or removed.
- A small sample of normalized records can be printed or inspected.

### Test Coverage

- Rating parser handles values like `4.1`, `4.1/5`, missing values, and invalid placeholders.
- Cost parser handles currency symbols, commas, missing values, and plain numeric values.
- Cuisine parser splits comma-separated cuisine strings.
- Repository returns non-empty data for a valid dataset load.

## 5. Phase 2: User Preferences, Filtering, and Scoring

### Objective

Build deterministic logic that converts user preferences into a ranked candidate list before invoking the LLM.

### Tasks

- Implement the `UserPreferences` model.
- Validate preference inputs.
- Convert budget labels into numeric ranges.
- Implement location matching.
- Implement cuisine matching.
- Implement minimum rating filtering.
- Implement budget filtering.
- Add candidate scoring using weighted signals.
- Add filter relaxation when strict filters return no results.
- Return the top candidates for LLM ranking.

### Suggested Files

```text
src/zomato_recommender/recommendation/
  __init__.py
  filtering.py
  scoring.py
```

### Filtering Order

1. Location.
2. Minimum rating.
3. Cuisine.
4. Budget.
5. Additional preferences.

### Filter Relaxation Order

If no results are found:

1. Relax additional preferences.
2. Relax cuisine.
3. Relax budget.
4. Relax minimum rating.

### Scoring Signals

| Signal | Weight |
| --- | ---: |
| Location match | 30 |
| Cuisine match | 25 |
| Rating strength | 20 |
| Budget fit | 15 |
| Additional preference match | 10 |

### Deliverables

- Validated preference schema.
- Budget range helper.
- Candidate filtering function.
- Candidate scoring function.
- Filter relaxation result metadata.

### Acceptance Criteria

- User can request restaurants by location, budget, cuisine, and rating.
- Results are sorted by deterministic score.
- Empty strict results trigger controlled relaxation.
- Returned candidates contain enough structured data for the prompt builder.
- Filtering works without any LLM dependency.

### Test Coverage

- Budget labels map correctly to low, medium, and high ranges.
- Location matching is case-insensitive.
- Cuisine matching supports single and multiple cuisines.
- Minimum rating filter excludes lower-rated restaurants.
- No-result cases return a fallback with `filters_relaxed = true`.

## 6. Phase 3: LLM Recommendation Engine

### Objective

Use an LLM to rank filtered candidate restaurants and generate user-friendly explanations.

### Tasks

- Implement prompt builder.
- Implement LLM client wrapper.
- Define expected structured response schema.
- Send only top filtered candidates to the LLM.
- Ask the LLM to rank the top 3 to 5 restaurants.
- Parse model output.
- Validate returned restaurant IDs against candidate records.
- Add retry or fallback behavior for invalid model responses.
- Add deterministic fallback when the LLM is unavailable.

### Suggested Files

```text
src/zomato_recommender/recommendation/
  prompt_builder.py
  llm_client.py
  engine.py
```

### Prompt Requirements

- Include user preferences.
- Include compact candidate records.
- Require JSON output.
- Instruct the model to use only provided restaurant data.
- Instruct the model not to invent ratings, costs, locations, or availability.

### Expected Response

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

### Deliverables

- Prompt builder function.
- LLM client abstraction.
- Recommendation engine orchestration.
- Response parser and validator.
- Deterministic fallback path.

### Acceptance Criteria

- LLM receives only filtered candidate restaurants.
- LLM returns ranked recommendations with explanations.
- Hallucinated restaurant IDs are rejected.
- Invalid or unavailable LLM responses fall back to deterministic recommendations.
- Final results include name, cuisine, rating, estimated cost, and explanation.

### Test Coverage

- Prompt includes all required user preferences.
- Prompt includes candidate data in compact structured form.
- Parser accepts valid LLM JSON.
- Parser rejects invalid JSON and hallucinated IDs.
- Engine returns fallback recommendations when LLM client raises an error.

## 7. Phase 4: User Interface or API

### Objective

Expose the recommendation system through a usable interface.

### Option A: CLI

Build this first if speed and simplicity matter most.

#### Tasks

- Prompt the user for location, budget, cuisine, rating, and additional preferences.
- Call the recommendation engine.
- Print formatted recommendations.
- Show filter relaxation notes when applicable.

#### Suggested File

```text
src/zomato_recommender/presentation/cli.py
```

### Option B: Streamlit UI

Build this first if an interactive demo is required.

#### Tasks

- Add input controls for location, budget, cuisine, minimum rating, and extra preferences.
- Add a recommendation button.
- Display recommendation cards or a table.
- Show summary and filter relaxation notes.

#### Suggested File

```text
src/zomato_recommender/presentation/streamlit_app.py
```

### Option C: FastAPI

Build this first if a frontend or external consumer will call the system.

#### Tasks

- Add `POST /recommendations`.
- Add `GET /health`.
- Add optional metadata endpoints for known locations and cuisines.
- Validate request and response schemas with Pydantic.

#### Suggested File

```text
src/zomato_recommender/presentation/api.py
```

### Recommended First Choice

Start with CLI or Streamlit for quick validation. Add FastAPI once the recommendation pipeline is stable.

### Deliverables

- One working user-facing interface.
- Clear output format.
- Error messages for invalid or incomplete input.

### Acceptance Criteria

- User can enter location, budget, cuisine, rating, and additional preferences.
- Interface displays top recommendations.
- Interface displays restaurant name, cuisine, rating, estimated cost, and explanation.
- Interface handles no-result and LLM-failure cases gracefully.

## 8. Phase 5: Testing, Observability, and Hardening

### Objective

Make the system reliable, debuggable, and safe to evolve.

### Tasks

- Add unit tests for core utilities.
- Add integration tests for end-to-end recommendation flow.
- Add fixture data for stable tests.
- Add logging for data load, filter counts, LLM status, and fallback usage.
- Add input size limits for free-text preferences.
- Add timeout handling for LLM calls.
- Add configuration validation.

### Suggested Files

```text
tests/
  fixtures/
    restaurants_sample.json
  test_normalization.py
  test_filtering.py
  test_scoring.py
  test_prompt_builder.py
  test_engine.py
```

### Logging Events

- Dataset load started and completed.
- Raw and cleaned row counts.
- Preference payload received.
- Candidate count after each filter.
- Filter relaxation applied.
- LLM request started and completed.
- LLM fallback used.

### Acceptance Criteria

- Core unit tests pass.
- End-to-end recommendation flow works with fixture data.
- LLM failure path is tested.
- Logs provide enough information to debug empty or poor recommendations.
- No API key or secret is logged.

## 9. Phase 6: Documentation and Deployment Readiness

### Objective

Prepare the project so another developer can install, configure, run, test, and deploy it.

### Tasks

- Update README with setup instructions.
- Document environment variables.
- Document how to run the selected interface.
- Document how to run tests.
- Add sample inputs and expected outputs.
- Add deployment notes for local, API, or Streamlit hosting.
- Add known limitations and future improvements.

### Suggested Documentation

```text
README.md
docs/
  problemStatement.md
  architecture.md
  implementation-plan.md
```

### Acceptance Criteria

- A new developer can install dependencies from the README.
- A new developer can run the app locally.
- A new developer can run tests.
- Required environment variables are clearly documented.
- Project limitations are explicit.

## 10. End-to-End Milestones

### Milestone 1: Deterministic Prototype

The system can load data, accept preferences, filter restaurants, and return top candidates without LLM involvement.

### Milestone 2: AI Recommendation Prototype

The system can pass filtered candidates to the LLM and return ranked recommendations with explanations.

### Milestone 3: Usable Demo

The system has a working CLI, Streamlit UI, or API endpoint for user interaction.

### Milestone 4: Tested and Documented Build

The system has meaningful tests, fallback behavior, and setup documentation.

## 11. Manual Validation Scenarios

Use these scenarios after each milestone:

| Scenario | Expected Behavior |
| --- | --- |
| Bangalore, Italian, medium budget, rating 4+ | Returns Italian restaurants in Bangalore within or near budget |
| Delhi, Chinese, low budget, quick service | Prioritizes Chinese restaurants and explains budget fit |
| Mumbai, high budget, date night | Returns higher-cost restaurants with suitable explanation if metadata supports it |
| Unknown location | Returns clear no-result or relaxed-filter response |
| Valid location with impossible rating threshold | Relaxes filters or explains why results are limited |
| LLM API key missing | Returns deterministic recommendations without crashing |
| LLM returns invalid output | Uses fallback recommendations |

## 12. Suggested Build Order

1. Create project files and dependency setup.
2. Implement models and configuration.
3. Implement dataset loading.
4. Implement normalization helpers.
5. Implement repository access.
6. Implement preference schema.
7. Implement filters and scoring.
8. Add deterministic recommendation engine.
9. Add prompt builder.
10. Add LLM client and parser.
11. Add fallback validation.
12. Add CLI or Streamlit interface.
13. Add tests.
14. Update README and deployment notes.

## 13. Risks and Mitigations

| Risk | Mitigation |
| --- | --- |
| Dataset columns differ from expectations | Inspect columns during ingestion and isolate mapping logic |
| LLM hallucinates restaurants | Validate all returned IDs against candidate records |
| Prompt becomes too large | Send only top 10 to 20 candidates |
| Strict filters return no results | Add controlled filter relaxation |
| Missing API key blocks development | Support deterministic fallback mode |
| Ratings or costs are messy strings | Centralize parsing in tested normalization helpers |
| Recommendations feel generic | Include user preferences and candidate facts clearly in the prompt |

## 14. Definition of Done

The project is complete when:

- The app loads and preprocesses the Zomato dataset.
- The user can provide location, budget, cuisine, minimum rating, and additional preferences.
- The system filters and scores restaurants deterministically.
- The LLM ranks candidate restaurants and provides explanations.
- The output displays restaurant name, cuisine, rating, estimated cost, and explanation.
- The system handles empty results, invalid input, missing API keys, and LLM failures gracefully.
- Tests cover normalization, filtering, prompt generation, parsing, and fallback behavior.
- Setup and run instructions are documented.

## 15. Future Enhancements

- Add user history and personalization.
- Add review sentiment analysis.
- Add vector search for semantic preference matching.
- Add location-aware distance ranking if coordinates are available.
- Add restaurant comparison view.
- Add response caching for repeated queries.
- Add production storage such as PostgreSQL or a search index.
- Add scheduled dataset refresh jobs.
