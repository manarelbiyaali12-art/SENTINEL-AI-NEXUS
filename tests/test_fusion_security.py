from fastapi.testclient import TestClient
import pytest
from apps.api.app.main import app
from apps.api.app import config

@pytest.mark.parametrize("path", ["/", "/cinema/index.html", "/studio", "/command", "/forest", "/executive", "/intelligence/index.html", "/operations/index.html", "/index.html", "/governance"])
def test_direct_page_requires_session(lifespan_app, path):
    r=TestClient(app).get(path,follow_redirects=False)
    assert r.status_code==303 and r.headers["location"]=="/login"
    assert r.headers["cache-control"]=="no-store"

@pytest.mark.parametrize("path", ["/predict", "/predict/batch", "/explain", "/votes", "/intelligence/trace", "/operations/evaluate"])
def test_anonymous_inference_denied(lifespan_app,path):
    assert TestClient(app).post("/api/v1"+path,json={}).status_code==401

@pytest.mark.parametrize("env", ["workstation","production","local","test"])
def test_passwordless_disabled_all_profiles(lifespan_app,monkeypatch,env):
    monkeypatch.setattr(config,"ENV",env)
    c=TestClient(app)
    assert c.post("/api/v1/auth/demo",json={"role":"fraud_analyst"}).status_code==403
    assert not c.cookies

def test_authenticated_page_works(as_role):
    r=as_role("fraud_analyst").get("/operations/index.html",follow_redirects=False)
    assert r.status_code==200 and r.headers["cache-control"]=="no-store"


def test_cinema_session_and_media_allowlist(as_role):
    c=as_role("fraud_analyst")
    assert c.get("/cinema/index.html").status_code==404
    assert c.get("/cinema/cinema.js").status_code==404
    r=c.get("/cinema/RC1_PREVIEW/SENTINEL_AI_5.0_PREVIEW_SANS_VOIX.mp4",headers={"Range":"bytes=0-63"})
    assert r.status_code==404
    assert c.get("/cinema/VOICE_STUDIO/films.json").status_code==404
    assert TestClient(app).get("/cinema/RC1_PREVIEW/SENTINEL_AI_5.0_PREVIEW_SANS_VOIX.mp4",follow_redirects=False).status_code==303
