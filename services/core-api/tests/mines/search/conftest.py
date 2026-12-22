import pytest


@pytest.fixture(autouse=True)
def mine_search_app_context(app):
    with app.app_context():
        yield
