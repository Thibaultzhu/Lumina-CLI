import getpass
import os
import secrets
import sys
import threading
import time

from argon2 import PasswordHasher

from . import deployment
from .catalog import MEDIA, compile_model, mock_models
from .core import cache, canonical, db, local, mock, mode, number, one, sign, uid
from .providers import Fault, identifier, provider

passwords = PasswordHasher()


def discover(client=provider):
    if mock:
        return None, list(mock_models(client))
    account = client.health_check()
    rows = []
    for k in MEDIA:
        items = client.discover_models(k)
        if not items:
            continue
        for item in items:
            mid = identifier(item["model_id"])
            detail, skill = client.get_model_schema(k, mid)
            rows.append(compile_model(k, item, detail, skill))
    if not rows:
        raise Fault("EMPTY_CATALOG")
    if client.health_check() != account:
        raise Fault("ACCOUNT_CHANGED")
    return account, rows


def sync():
    with db() as c:
        if not one(c, "select pg_try_advisory_xact_lock(82502) as ok")["ok"]:
            raise Fault("SYNC_BUSY")
        account, rows = discover()
        if len(set(x[0] for x in rows)) != len(rows):
            raise Fault("DUPLICATE_MODEL")
        if not mock and one(
            c,
            "select 1 from model_schema_versions s join models m on m.id=s.model_id and m.version=s.version where m.listed and raw->>'account' is distinct from %s limit 1",
            account,
        ):
            raise Fault("ACCOUNT_CHANGED")
        c.execute("update models set listed=false where provider_id=%s", (mode,))
        for alias, name, schema in rows:
            raw = dict(account=account, definition=schema)
            version = sign(canonical(raw))[:16]
            c.execute(
                """insert into models(id,name,provider_id,upstream_id,version) values(%s,%s,%s,%s,%s)
              on conflict(id) do update set version=excluded.version,name=excluded.name,listed=true,synced_at=clock_timestamp()""",
                (alias, name, mode, schema["upstream_id"], version),
            )
            c.execute(
                "insert into model_schema_versions values(%s,%s,%s,%s,now()) on conflict do nothing",
                (alias, version, canonical(raw), canonical(schema)),
            )
    return version


def refresh():
    try:
        sync()
        cache.set("catalog:status", "ready")
        deployment.record("catalog")
    except Exception as exc:
        cache.set("catalog:status", getattr(exc, "code", type(exc).__name__))
        deployment.record("catalog", getattr(exc, "code", type(exc).__name__))
    finally:
        cache.delete("catalog:busy")


def start_sync(manual=False):
    if not manual and not mock:
        with db() as c:
            if one(c, "select 1 from connections where tenant_id='local'"):
                return False
    if not manual and not deployment.due("catalog"):
        return
    if cache.set("catalog:busy", str(time.time()), nx=True, ex=3600):
        threading.Thread(target=refresh, daemon=True).start()
        return True
    return False


def create_user(c, name, password, tenant="local", role="user"):
    if (
        not mock
        and tenant != "local"
        and one(c, "select 1 from users where tenant_id=%s", tenant)
    ):
        raise ValueError("Personal workspace already owned")
    c.execute(
        "insert into tenants(id,name,retention,active_limit) values(%s,%s,%s,%s) on conflict do nothing",
        (tenant, tenant, number("RETENTION_DAYS", 7), 4 if mock else 1),
    )
    c.execute(
        "insert into provider_credentials values(%s,%s,%s,true) on conflict do nothing",
        (mode + "-" + tenant, mode, tenant),
    )
    user = uid("usr_")
    c.execute(
        "insert into users values(%s,%s,%s,%s,%s)",
        (user, tenant, name, passwords.hash(password), role),
    )
    if not mock and tenant != "local":
        c.execute(
            "insert into connections(tenant_id,owner_id,revision) values(%s,%s,%s)",
            (tenant, user, uid()),
        )
    return user


def init():
    os.umask(0o077)
    with db() as c:
        if one(c, "select id from providers where id!=%s", mode):
            raise RuntimeError("Use a separate database per provider")
        c.execute(
            "insert into providers values(%s,%s,true) on conflict do nothing",
            (mode, "1" if mock else "1.0.3"),
        )
        if not one(c, "select id from users where username='admin'"):
            pw = secrets.token_urlsafe(22)
            with (local / ("admin-" + mode)).open("x") as f:
                f.write(pw + "\n")
            create_user(c, "admin", pw, role="admin")
    with db() as c:
        ready = one(
            c,
            """select 1 from models m join model_schema_versions s on s.model_id=m.id and s.version=m.version where m.listed and s.normalized ? 'branches' limit 1""",
        )
    if mock or not ready:
        if not mock and not provider.call("auth", "list")["credentials"]:
            cache.set("catalog:status", "BINDING_REQUIRED")
            deployment.record("catalog", "BINDING_REQUIRED")
            return
        sync()
        deployment.record("catalog")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        _, name, tenant = sys.argv
        pw = getpass.getpass("Password (12+ chars): ")
        if len(pw) < 12:
            raise ValueError("Too short")
        with db() as c:
            create_user(c, name, pw, tenant)
    else:
        init()
