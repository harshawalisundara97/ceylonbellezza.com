from app.config import settings


def _preflight(client, origin):
    return client.options(
        "/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )


def test_cors_allows_configured_frontend_origin(client):
    response = _preflight(client, settings.frontend_url)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == settings.frontend_url


def test_cors_rejects_other_origins(client):
    response = _preflight(client, "https://not-the-frontend.example")
    assert "access-control-allow-origin" not in response.headers
