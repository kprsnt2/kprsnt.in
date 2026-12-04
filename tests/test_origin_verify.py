"""
Origin verification: only requests that came through Cloudflare may choose the
rate-limit IP (CF-Connecting-IP) or skip the *.run.app redirect (CF-Ray).

kprsnt.in reaches Cloud Run through a domain mapping, so a client can connect
to Google's front end directly (Host: kprsnt.in), skip Cloudflare and send any
CF-* header. With ORIGIN_VERIFY_SECRET set, a request proves it came through
Cloudflare with the X-Origin-Verify header that a Cloudflare Transform Rule
adds. All offline.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SECRET = "test-origin-secret-0123456789abcdef"
RUN_APP_HOST = "kprsnt-in-abc123-el.a.run.app"

# A direct request as Cloud Run sees it: the client's own X-Forwarded-For with
# its real address appended by Google's front end, plus forged Cloudflare headers.
DIRECT = {
    "CF-Connecting-IP": "198.51.100.77",
    "CF-Ray": "forged-IAD",
    "X-Real-IP": "198.51.100.78",
    "X-Forwarded-For": "198.51.100.79, 203.0.113.50",
}
DIRECT_PEER = "203.0.113.50"


@pytest.fixture(scope="module")
def app():
    from api.index import app

    app.config.update(TESTING=True)
    return app


@pytest.fixture
def check_on(monkeypatch):
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", SECRET)


@pytest.fixture
def check_off(monkeypatch):
    monkeypatch.delenv("ORIGIN_VERIFY_SECRET", raising=False)


@pytest.fixture
def canonical(monkeypatch):
    import api.index as idx

    monkeypatch.setattr(idx, "_CANONICAL_HOST", "kprsnt.in")


def client_ip(app, headers):
    from flask import request

    from api.services.security import get_client_ip

    with app.test_request_context("/", headers=headers, environ_base={"REMOTE_ADDR": "169.254.8.1"}):
        return get_client_ip(request)


def test_direct_request_cannot_choose_its_rate_limit_ip(app, check_on):
    assert client_ip(app, DIRECT) == DIRECT_PEER


def test_request_through_cloudflare_is_keyed_by_the_visitor(app, check_on):
    headers = {"CF-Connecting-IP": "198.51.100.4", "X-Origin-Verify": SECRET,
               "X-Forwarded-For": "198.51.100.4, 172.68.10.20"}
    assert client_ip(app, headers) == "198.51.100.4"


@pytest.mark.parametrize("bad", ["", "nope", SECRET + "x", SECRET[:-1], "é" + SECRET])
def test_wrong_secret_counts_as_direct(app, check_on, bad):
    assert client_ip(app, dict(DIRECT, **{"X-Origin-Verify": bad})) == DIRECT_PEER


def test_without_the_secret_nothing_changes(app, check_off):
    # Deploying this code before Cloudflare and Cloud Run are configured is safe.
    assert client_ip(app, DIRECT) == "198.51.100.77"


def test_forged_cf_ray_no_longer_skips_the_run_app_redirect(app, check_on, canonical):
    with app.test_client() as c:
        assert c.get("/", headers={"Host": RUN_APP_HOST, "CF-Ray": "forged"}).status_code == 308
        assert c.get("/", headers={"Host": RUN_APP_HOST, "CF-Ray": "abc-IAD",
                                   "X-Origin-Verify": SECRET}).status_code == 200


def test_canonical_host_is_served_either_way(app, check_on, canonical):
    # A direct request to kprsnt.in is not blocked, it just is not trusted.
    with app.test_client() as c:
        assert c.get("/", headers={"Host": "kprsnt.in"}).status_code == 200


def test_health_reports_the_origin_check(app, monkeypatch):
    with app.test_client() as c:
        monkeypatch.delenv("ORIGIN_VERIFY_SECRET", raising=False)
        assert c.get("/health").get_json()["origin_check"] == "off"
        monkeypatch.setenv("ORIGIN_VERIFY_SECRET", SECRET)
        assert c.get("/health").get_json()["origin_check"] == "unverified"
        assert c.get("/health", headers={"X-Origin-Verify": SECRET}).get_json()["origin_check"] == "verified"


def test_non_ascii_secrets_get_404_not_500(app, monkeypatch):
    """secrets.compare_digest() raises TypeError on non-ASCII str input."""
    monkeypatch.setenv("PRIVATE_API_TOKEN", "real-private-token")
    monkeypatch.setenv("AGENT_VAULT_TOKEN", "real-vault-token")
    with app.test_client() as c:
        assert c.get("/api/jobs/data", headers={"X-Private-Token": "é"}).status_code == 404
        assert c.get("/vault/%C3%A9").status_code == 404
