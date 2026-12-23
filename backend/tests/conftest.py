import pytest
from fastapi.testclient import TestClient

from app.api import app
from app.core import db, env, mock, uid
from app.registry import create_user


@pytest.fixture(scope="session")
def platform_admin():
    assert mock and env["TEST_STACK"] == "lumina-spec"
    name, pw = uid("mgr"), uid()
    with db() as c:
        c.execute(
            "insert into providers values('mock','1',true) on conflict do nothing"
        )
        create_user(c, name, pw, "local", "admin")
    cl = TestClient(app)
    cl.headers["X-CSRF"] = cl.post(
        "/admin/login", json=dict(username=name, password=pw)
    ).json()["csrf"]
    return cl
