
import pytest
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient


@pytest.fixture(autouse=True)
def _reset_counters(request):
    """`counters` is a raw collection (not a model), so Django's test flush doesn't clear it."""
    if "django_db_setup" in request.fixturenames or request.node.get_closest_marker("django_db"):
        from django.db import connection

        request.getfixturevalue("django_db_setup")
        connection.get_collection("counters").delete_many({})
    yield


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
