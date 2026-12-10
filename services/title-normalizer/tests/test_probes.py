import pytest

from app import create_app


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock():
    return FakeClock()


def make(clock, ready_after=5):
    return create_app(ready_after=ready_after, clock=clock).test_client()


def test_not_ready_at_once(clock):
    response = make(clock).get("/readyz")
    assert response.status_code == 503
    assert response.get_json() == {"status": "starting"}


def test_not_ready_before_the_window_ends(clock):
    client = make(clock)
    clock.advance(4.9)
    assert client.get("/readyz").status_code == 503


def test_ready_at_the_window_and_after(clock):
    client = make(clock)
    clock.advance(5)
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ready"}
    clock.advance(100)
    assert client.get("/readyz").status_code == 200


def test_unset_window_is_ready_at_once(clock):
    assert make(clock, ready_after=None).get("/readyz").status_code == 200


def test_livez_is_200_in_every_case(clock):
    client = make(clock)
    for step in (0, 4.9, 0.1, 50):
        clock.advance(step)
        response = client.get("/livez")
        assert response.status_code == 200
        assert response.get_json() == {"status": "ok"}


def test_health_is_unchanged(clock):
    response = make(clock).get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_invoke_is_untouched(clock):
    response = make(clock).post("/invoke", json={"title": "  buy   milk "})
    assert response.status_code == 200
    assert response.get_json() == {"title": "Buy milk"}
    assert make(clock).post("/invoke", json={"title": 1}).status_code == 400


def test_window_comes_from_the_environment(monkeypatch, clock):
    monkeypatch.setenv("READY_AFTER_SECONDS", "3")
    client = create_app(clock=clock).test_client()
    assert client.get("/readyz").status_code == 503
    clock.advance(3)
    assert client.get("/readyz").status_code == 200


@pytest.mark.parametrize("value", ["abc", "nan", "inf", "-inf", "-1"])
def test_bad_window_raises_at_start(monkeypatch, value):
    monkeypatch.setenv("READY_AFTER_SECONDS", value)
    with pytest.raises(ValueError):
        create_app()
