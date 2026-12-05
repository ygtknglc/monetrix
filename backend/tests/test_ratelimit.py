from concurrent.futures import ThreadPoolExecutor

from app.ratelimit import RateLimiter
from test_auth import PASSWORD, login, register


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_limit_and_window_expiry():
    clock = Clock()
    limiter = RateLimiter(2, 60, clock)
    assert [limiter.allow("k") for _ in range(3)] == [True, True, False]
    clock.now = 59
    assert limiter.allow("k") is False  # refused attempts do not extend the window
    clock.now = 61
    assert limiter.allow("k") is True


def test_keys_are_independent_and_release_frees_a_slot():
    limiter = RateLimiter(1, 60)
    assert limiter.allow("a") and limiter.allow("b") and not limiter.allow("a")
    limiter.release("a")
    assert limiter.allow("a")


def test_parallel_callers_cannot_exceed_the_limit():
    limiter = RateLimiter(10, 60)
    with ThreadPoolExecutor(20) as pool:
        assert sum(pool.map(lambda _: limiter.allow("k"), range(200))) == 10


def test_old_keys_are_forgotten():
    clock = Clock()
    limiter = RateLimiter(1, 60, clock, max_keys=3)
    for key in "abc":
        limiter.allow(key)
    clock.now = 61
    limiter.allow("d")
    assert len(limiter) == 1


def test_eleventh_failed_login_is_429(client):
    register(client)
    assert [login(client, password="wrong-password-x").status_code for _ in range(10)] == [401] * 10
    blocked = login(client, password=PASSWORD)  # even the right password waits out the window
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0


def test_successful_logins_are_not_counted(client):
    register(client)
    assert {login(client).status_code for _ in range(15)} == {200}


def test_login_limit_ignores_email_case(client):
    register(client)
    for number in range(10):
        login(client, email="ali@x.com" if number % 2 else "ALI@x.com", password="wrong-password-x")
    assert login(client, email="Ali@X.com").status_code == 429
