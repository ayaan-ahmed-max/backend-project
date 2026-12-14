"""The browser client is served by Flask at /ui/ (Ayaan, integration).
Same address as the API, so `python run.py` is the only step and no CORS is needed.
"""

import pytest


def test_root_redirects_to_the_site(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/ui/")


def test_ui_serves_the_browse_page(client):
    response = client.get("/ui/")
    assert response.status_code == 200
    assert b"Game Shelf" in response.data


@pytest.mark.parametrize("page", [
    "index.html", "login.html", "register.html", "collection.html",
    "styles.css", "api.js", "session.js", "browse.js", "reviews.js",
])
def test_every_page_and_file_loads(client, page):
    assert client.get(f"/ui/{page}").status_code == 200


def test_a_missing_file_uses_the_error_contract(client):
    response = client.get("/ui/nope.html")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == 404


def test_files_outside_the_folder_cannot_be_read(client):
    assert client.get("/ui/../app/__init__.py").status_code == 404
    assert client.get("/ui/%2e%2e/.env.example").status_code == 404
