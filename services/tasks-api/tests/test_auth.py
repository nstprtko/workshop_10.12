import pytest

from app import create_app

TOKEN = "test-token-1"
BODY = {"title": "  buy   milk "}


class StubNormalizer:
    def __init__(self):
        self.calls = []

    def normalize(self, title):
        self.calls.append(title)
        return " ".join(title.split()).capitalize()


@pytest.fixture
def stub():
    return StubNormalizer()


@pytest.fixture
def client(stub):
    return create_app(normalizer=stub, api_token=TOKEN).test_client()


def bearer(token=TOKEN):
    return {"Authorization": f"Bearer {token}"}


def test_post_without_header_is_401(client, stub):
    response = client.post("/tasks", json=BODY)
    assert response.status_code == 401
    assert response.get_json() == {"error": "unauthorized"}
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert stub.calls == []


def test_post_with_wrong_token_is_401(client):
    assert client.post("/tasks", json=BODY, headers=bearer("wrong")).status_code == 401


def test_post_with_other_scheme_is_401(client):
    response = client.post("/tasks", json=BODY, headers={"Authorization": f"Basic {TOKEN}"})
    assert response.status_code == 401


def test_post_with_bare_token_is_401(client):
    assert client.post("/tasks", json=BODY, headers={"Authorization": TOKEN}).status_code == 401


def test_post_with_right_token_is_201(client):
    response = client.post("/tasks", json=BODY, headers=bearer())
    assert response.status_code == 201
    assert response.get_json()["title"] == "Buy milk"


def test_scheme_is_case_insensitive(client):
    headers = {"Authorization": f"bearer {TOKEN}"}
    assert client.post("/tasks", json=BODY, headers=headers).status_code == 201


def test_delete_without_header_is_401(client):
    client.post("/tasks", json=BODY, headers=bearer())
    assert client.delete("/tasks/1").status_code == 401
    assert client.get("/tasks/1").status_code == 200


def test_delete_with_token_is_204_then_404(client):
    client.post("/tasks", json=BODY, headers=bearer())
    assert client.delete("/tasks/1", headers=bearer()).status_code == 204
    assert client.delete("/tasks/1", headers=bearer()).status_code == 404


def test_invalid_body_without_header_is_401_not_400(client):
    assert client.post("/tasks", json={"title": ""}).status_code == 401
    assert client.post("/tasks", data="not json").status_code == 401


def test_invalid_body_with_token_is_400(client):
    assert client.post("/tasks", json={"title": ""}, headers=bearer()).status_code == 400


@pytest.mark.parametrize("path", ["/tasks", "/health", "/livez", "/readyz", "/metrics"])
def test_open_endpoints_need_no_token(client, path):
    assert client.get(path).status_code == 200


def test_get_one_task_needs_no_token(client):
    client.post("/tasks", json=BODY, headers=bearer())
    assert client.get("/tasks/1").status_code == 200


def test_empty_token_means_no_check(stub):
    client = create_app(normalizer=stub, api_token="").test_client()
    assert client.post("/tasks", json=BODY).status_code == 201


def test_unset_token_means_no_check(stub):
    client = create_app(normalizer=stub).test_client()
    assert client.post("/tasks", json=BODY).status_code == 201


def test_token_comes_from_the_environment(monkeypatch, stub):
    monkeypatch.setenv("API_TOKEN", TOKEN)
    client = create_app(normalizer=stub).test_client()
    assert client.post("/tasks", json=BODY).status_code == 401
    assert client.post("/tasks", json=BODY, headers=bearer()).status_code == 201


def test_empty_environment_token_means_no_check(monkeypatch, stub):
    monkeypatch.setenv("API_TOKEN", "")
    client = create_app(normalizer=stub).test_client()
    assert client.post("/tasks", json=BODY).status_code == 201


def test_non_ascii_header_does_not_crash(client):
    response = client.post("/tasks", json=BODY, headers=bearer("tokén"))
    assert response.status_code == 401


def test_non_ascii_token_is_accepted_when_it_matches(stub):
    client = create_app(normalizer=stub, api_token="tok\u00e9n").test_client()
    # A real server hands header text over as latin-1 of the raw UTF-8 bytes.
    sent = "tok\u00e9n".encode("utf-8").decode("latin-1")
    assert client.post("/tasks", json=BODY, headers=bearer(sent)).status_code == 201
    assert client.post("/tasks", json=BODY, headers=bearer("token")).status_code == 401
