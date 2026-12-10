import pytest

from app import create_app


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class RaisingNormalizer:
    def __init__(self):
        self.calls = []

    def normalize(self, title):
        self.calls.append(title)
        raise RuntimeError("must not be called by a probe")


class NoneNormalizer(RaisingNormalizer):
    def normalize(self, title):
        self.calls.append(title)
        return None


@pytest.fixture
def clock():
    return FakeClock()


def make(clock, ready_after=5, normalizer=None):
    app = create_app(normalizer=normalizer or NoneNormalizer(), ready_after=ready_after, clock=clock)
    return app.test_client()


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


def test_livez_is_200_in_every_case(clock):
    client = make(clock)
    assert client.get("/livez").get_json() == {"status": "ok"}
    for step in (0, 4.9, 0.1, 50):
        clock.advance(step)
        assert client.get("/livez").status_code == 200


def test_unset_window_is_ready_at_once(clock):
    assert make(clock, ready_after=None).get("/readyz").status_code == 200


def test_zero_window_is_ready_at_once(clock):
    assert make(clock, ready_after=0).get("/readyz").status_code == 200


@pytest.mark.parametrize("normalizer", [RaisingNormalizer, NoneNormalizer])
def test_readyz_never_calls_the_normalizer(clock, normalizer):
    stub = normalizer()
    client = make(clock, normalizer=stub)
    assert client.get("/readyz").status_code == 503
    clock.advance(5)
    assert client.get("/readyz").status_code == 200
    assert stub.calls == []


def test_health_is_unchanged(clock):
    client = make(clock)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_window_comes_from_the_environment(monkeypatch, clock):
    monkeypatch.setenv("READY_AFTER_SECONDS", "3")
    client = create_app(normalizer=NoneNormalizer(), clock=clock).test_client()
    assert client.get("/readyz").status_code == 503
    clock.advance(3)
    assert client.get("/readyz").status_code == 200


def test_empty_environment_window_is_ready_at_once(monkeypatch, clock):
    monkeypatch.setenv("READY_AFTER_SECONDS", "")
    client = create_app(normalizer=NoneNormalizer(), clock=clock).test_client()
    assert client.get("/readyz").status_code == 200


def test_real_clock_with_a_short_window():
    client = create_app(normalizer=NoneNormalizer(), ready_after=0.05).test_client()
    assert client.get("/readyz").status_code == 503
    import time

    time.sleep(0.1)
    assert client.get("/readyz").status_code == 200


@pytest.mark.parametrize("value", ["abc", "nan", "inf", "-inf", "-1", "-0.5"])
def test_bad_window_raises_at_start(monkeypatch, value):
    monkeypatch.setenv("READY_AFTER_SECONDS", value)
    with pytest.raises(ValueError):
        create_app(normalizer=NoneNormalizer())
