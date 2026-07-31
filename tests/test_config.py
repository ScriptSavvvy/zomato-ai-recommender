import pytest

from zomato_recommender.config import Settings


def test_settings_reject_blank_dataset_name() -> None:
    with pytest.raises(ValueError):
        Settings(dataset_name=" ")


def test_settings_reject_blank_model_name() -> None:
    with pytest.raises(ValueError):
        Settings(openai_model=" ")
