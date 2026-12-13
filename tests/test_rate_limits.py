import pytest

from utils.rate_limit import SlidingWindowLimiter, is_public_ip

PUBLIC = {"REMOTE_ADDR": "8.8.8.8"}


def make_app(monkeypatch, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    import app as flask_app
    return flask_app.create_app()


def test_limiter_window_and_retry_after():
    t = [0.0]
    lim = SlidingWindowLimiter(3, 10, clock=lambda: t[0])
    assert [lim.allow("a") for _ in range(4)] == [True, True, True, False]
    assert lim.allow("b") is True and 1 <= lim.retry_after("a") <= 10
    t[0] = 11
    assert lim.allow("a") is True


def test_is_public_ip():
    assert is_public_ip("8.8.8.8") and not is_public_ip("10.0.0.7") and not is_public_ip("127.0.0.1") and not is_public_ip("")


def test_guessing_ids_gets_blocked_after_too_many_misses(monkeypatch):
    app = make_app(monkeypatch, SL_RATE_MISSES=5)
    with app.test_client() as c:
        codes = [c.get(f"/api/records?business_id=u_guess{i}", environ_overrides=PUBLIC).status_code for i in range(8)]
        assert codes[:5] == [200] * 5 and codes[5:] == [429] * 3
        r = c.get("/api/risk-assessment?business_id=u_other", environ_overrides=PUBLIC)
        assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
        # another visitor (different address) is not affected
        assert c.get("/api/records?business_id=u_x", environ_overrides={"REMOTE_ADDR": "1.1.1.1"}).status_code == 200


def test_normal_use_of_an_existing_business_is_never_blocked(monkeypatch):
    app = make_app(monkeypatch, SL_RATE_MISSES=5)
    with app.test_client() as c:
        rec = dict(business_id="u_" + "ab" * 32, business_type="Papad", quantity_produced=10, quantity_sold=8, selling_price=10, expenses=50)
        assert c.post("/api/records", json=rec, environ_overrides=PUBLIC).status_code == 200
        codes = [c.get("/api/records?business_id=" + rec["business_id"], environ_overrides=PUBLIC).status_code for _ in range(30)]
        assert codes == [200] * 30


def test_upload_flood_is_limited(monkeypatch):
    app = make_app(monkeypatch, SL_RATE_HEAVY=3)
    with app.test_client() as c:
        codes = [c.post("/api/ocr", data={"business_id": "x1"}, environ_overrides=PUBLIC).status_code for _ in range(6)]
        assert 429 in codes and codes.index(429) == 3


def test_overall_limit(monkeypatch):
    app = make_app(monkeypatch, SL_RATE_GENERAL=10)
    with app.test_client() as c:
        codes = [c.get("/api/business-types", environ_overrides=PUBLIC).status_code for _ in range(12)]
        assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]


def test_limits_are_off_for_private_addresses_so_a_proxy_cannot_lock_everyone_out(monkeypatch):
    app = make_app(monkeypatch, SL_RATE_MISSES=2, SL_RATE_GENERAL=3)
    with app.test_client() as c:                         # default test address is 127.0.0.1
        assert all(c.get(f"/api/records?business_id=u_g{i}").status_code == 200 for i in range(20))


def test_forwarded_address_is_used_when_a_proxy_is_trusted(monkeypatch):
    app = make_app(monkeypatch, SL_TRUSTED_PROXIES=1, SL_RATE_MISSES=2)
    with app.test_client() as c:
        h = {"X-Forwarded-For": "9.9.9.9"}
        codes = [c.get(f"/api/records?business_id=u_g{i}", headers=h).status_code for i in range(4)]
        assert codes == [200, 200, 429, 429]
