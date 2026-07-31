from zomato_recommender.presentation.streamlit_app import default_cuisines


def test_default_cuisines_prefers_italian_when_available() -> None:
    assert default_cuisines(["Cafe", "Italian", "Chinese"]) == ["Italian"]


def test_default_cuisines_returns_empty_without_italian() -> None:
    assert default_cuisines(["Cafe", "Chinese"]) == []
