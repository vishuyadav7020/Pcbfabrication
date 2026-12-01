
import pytest
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()  # reset throttles between tests
    yield
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def seeded(db):
    call_command("seed_demo", "--reset", verbosity=0)
