from zomato_recommender.config import Settings
from zomato_recommender.data.ingestion import load_restaurants_from_rows
from zomato_recommender.presentation.api import ApiState, create_app


RAW_ROWS = [
    {
        "Restaurant Name": "Pasta House",
        "City": "Bangalore",
        "Cuisines": "Italian, Cafe",
        "Approx_Cost(for two people)": "900",
        "Rate": "4.5/5",
        "Votes": "100",
        "Highlights": "Family Friendly",
    },
    {
        "Restaurant Name": "Dragon Bowl",
        "City": "Delhi",
        "Cuisines": "Chinese",
        "Approx_Cost(for two people)": "500",
        "Rate": "3.9",
        "Votes": "91",
    },
]


class FixtureState(ApiState):
    def __init__(self) -> None:
        super().__init__(Settings(max_llm_candidates=5, default_result_count=2))
        self._restaurants = load_restaurants_from_rows(RAW_ROWS)


def client():
    from fastapi.testclient import TestClient

    return TestClient(create_app(FixtureState()))


def test_health_endpoint() -> None:
    response = client().get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_web_app_root_serves_desktop_ui() -> None:
    response = client().get("/")

    assert response.status_code == 200
    assert "Zomato AI Recommender" in response.text
    assert "/static/app.js" in response.text


def test_recommendations_endpoint_returns_results() -> None:
    response = client().post(
        "/recommendations",
        json={
            "location": "Bangalore",
            "budget": "medium",
            "cuisines": ["Italian"],
            "minimum_rating": 4.0,
            "result_count": 1,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["recommendations"][0]["name"] == "Pasta House"
    assert payload["fallback_used"]


def test_recommendations_endpoint_validates_payload() -> None:
    response = client().post(
        "/recommendations",
        json={
            "location": "",
            "minimum_rating": 6,
        },
    )

    assert response.status_code == 422


def test_metadata_endpoints() -> None:
    api_client = client()

    locations = api_client.get("/metadata/locations")
    cuisines = api_client.get("/metadata/cuisines")

    assert locations.status_code == 200
    assert cuisines.status_code == 200
    assert locations.json() == {"locations": ["Bangalore", "Delhi"]}
    assert cuisines.json() == {"cuisines": ["Cafe", "Chinese", "Italian"]}
