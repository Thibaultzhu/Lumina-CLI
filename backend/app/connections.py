"""Personal Lumina accounts. Never activate a credential in another user's CLI home."""

import json
import shutil
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from . import deployment
from .core import (
    cache,
    canonical,
    cipher,
    db,
    home,
    local,
    mock,
    mode,
    one,
    sign,
    uid,
)
from .providers import Fault, LuminaProvider, provider
from .registry import discover


def connection(c, tenant, lock=False):
    return one(
        c,
        "select * from connections where tenant_id=%s"
        + (" for update" if lock else ""),
        tenant,
    )


@contextmanager
def isolated(tenant, vault=None):
    base = local / "sessions"
    base.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        directory = Path(tmp).resolve()
        cli = directory / ".byteartist-cli"
        cli.mkdir(mode=0o700)
        shutil.copytree(home / ".byteartist-cli/installations", cli / "installations")
        if vault:
            saved = json.loads(cipher.decrypt(bytes(vault)))
            if saved["tenant"] != tenant:
                raise Fault("BINDING_MISMATCH")
            private = cli / "credentials"
            for rel, body in saved["files"].items():
                path = (private / rel).resolve()
                if not path.is_relative_to(private):
                    raise Fault("INVALID_VAULT")
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                path.write_text(body)
                path.chmod(0o600)
        yield LuminaProvider(directory)


def seal(tenant, client):
    folder = client.directory / ".byteartist-cli/credentials"
    files = {}
    for path in folder.rglob("*"):
        if path.is_symlink() or not path.resolve().is_relative_to(folder):
            raise Fault("INVALID_VAULT")
        if path.is_file():
            files[str(path.relative_to(folder))] = path.read_text()
    if not files:
        raise Fault("AUTH_NOT_SAVED")
    return cipher.encrypt(canonical(dict(tenant=tenant, files=files)).encode())


@contextmanager
def client_for(tenant):
    with db() as c:
        row = connection(c, tenant)
    if row is None:
        if not mock and tenant != "local":
            raise Fault("BINDING_REQUIRED")
        yield provider
        return
    if not row["account"]:
        raise Fault("BINDING_REQUIRED")
    if mock:
        yield provider
    else:
        if not row["vault"]:
            raise Fault("BINDING_REQUIRED")
        with isolated(tenant, row["vault"]) as client:
            yield client


def summary(client):
    user = client.call("me")["user"]
    credits = client.call("credits", "summary")["data"]["current_available"]
    return str(user.get("user_name") or "Lumina")[
        :80
    ], None if credits is None else str(credits)


def ensure_idle(c, tenant):
    c.execute("select pg_advisory_xact_lock(82501)")
    if one(
        c,
        "select 1 from generation_tasks where tenant_id=%s and completed_at is null limit 1",
        tenant,
    ):
        raise Fault("TASKS_IN_PROGRESS")


def publish(tenant, user, expected, account, display, balance, vault, rows, replace):
    with db() as c:
        if replace:
            ensure_idle(c, tenant)
        current = connection(c, tenant, True)
        if (
            (current and current["revision"]) != expected
            or current
            and current["owner_id"] != user
        ):
            raise Fault("BINDING_CHANGED")
        if not replace and (not current or current["account"] != account):
            raise Fault("ACCOUNT_CHANGED")
        if replace and (
            (current and current["account"] and current["account"] != account)
            or not current
        ):
            c.execute("update api_keys set revoked=true where tenant_id=%s", (tenant,))
        c.execute(
            """insert into connections(tenant_id,owner_id,revision,account,display_name,balance,vault,refreshed_at)
        values(%s,%s,%s,%s,%s,%s,%s,now()) on conflict(tenant_id) do update set revision=excluded.revision,
        account=excluded.account,display_name=excluded.display_name,balance=excluded.balance,vault=excluded.vault,refreshed_at=now()""",
            (tenant, user, uid(), account, display, balance, vault),
        )
        c.execute("delete from workspace_models where tenant_id=%s", (tenant,))
        for alias, name, schema in rows:
            raw = dict(account=account, definition=schema, workspace=sign(tenant))
            version = sign(canonical(raw))[:16]
            c.execute(
                """insert into models(id,name,provider_id,upstream_id,version,listed) values(%s,%s,%s,%s,%s,false) on conflict do nothing""",
                (alias, name, mode, schema["upstream_id"], version),
            )
            c.execute(
                "insert into model_schema_versions values(%s,%s,%s,%s,now()) on conflict do nothing",
                (alias, version, canonical(raw), canonical(schema)),
            )
            c.execute(
                "insert into workspace_models values(%s,%s,%s,%s)",
                (tenant, alias, version, name),
            )


def disconnect(tenant, user):
    with db() as c:
        ensure_idle(c, tenant)
        row = connection(c, tenant, True)
        if not row or row["owner_id"] != user:
            raise Fault("BINDING_REQUIRED")
        c.execute(
            "update connections set vault=null,account=null,balance=null,display_name=null,refreshed_at=null,revision=%s where tenant_id=%s",
            (uid(), tenant),
        )
        c.execute("delete from workspace_models where tenant_id=%s", (tenant,))
        c.execute("update api_keys set revoked=true where tenant_id=%s", (tenant,))
        c.execute("delete from sync_clock where scope=%s", ("user:" + tenant,))
    cache.delete("binding:status:" + tenant)


def run(tenant, user, expected, action, key, token):
    status = "binding:status:" + tenant
    try:
        if mock:
            _, rows = discover()
            publish(
                tenant,
                user,
                expected,
                sign(tenant),
                "Mock · 本地模拟",
                None,
                None,
                rows,
                action != "refresh",
            )
        else:
            ctx = client_for(tenant) if action == "refresh" else isolated(tenant)
            with ctx as client:
                if action != "refresh":
                    client.authorize(key)
                    key = None
                fingerprint = client.health_check()
                display, balance = summary(client)
                cache.setex(status, 3600, "syncing")
                account, rows = discover(client)
                if account != fingerprint:
                    raise Fault("ACCOUNT_CHANGED")
                publish(
                    tenant,
                    user,
                    expected,
                    account,
                    display,
                    balance,
                    seal(tenant, client),
                    rows,
                    action != "refresh",
                )
        deployment.record("user:" + tenant)
        cache.setex(status, 86400, "ready")
    except Exception as exc:
        cache.setex(
            status, 3600, exc.code if isinstance(exc, Fault) else "CONNECTION_FAILED"
        )
        deployment.record("user:" + tenant, getattr(exc, "code", "CONNECTION_FAILED"))
    finally:
        cache.eval(
            "if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('del',KEYS[1]) end",
            1,
            "binding:lock:" + tenant,
            token,
        )


def start(tenant, user, action, key=None):
    with db() as c:
        row = connection(c, tenant)
        if row and row["owner_id"] != user or not row and tenant != "local":
            raise Fault("NOT_OWNER")
        if action == "refresh" and (not row or not row["account"]):
            raise Fault("BINDING_REQUIRED")
        if action != "refresh":
            ensure_idle(c, tenant)
    token = uid()
    if not cache.set("binding:lock:" + tenant, token, nx=True, ex=1200):
        raise Fault("BINDING_BUSY")
    cache.setex(
        "binding:status:" + tenant,
        3600,
        "authorizing" if action == "web" else "verifying",
    )
    threading.Thread(
        target=run,
        args=(tenant, user, row and row["revision"], action, key, token),
        daemon=True,
    ).start()


def due():
    with db() as c:
        rows = c.execute(
            """select x.tenant_id,x.owner_id from connections x join users u on x.owner_id=u.id
          join tenants t on t.id=x.tenant_id left join sync_clock s on s.scope='user:'||x.tenant_id
          where x.account is not null and u.enabled and t.enabled and (s.attempted is null or
          s.attempted+make_interval(secs=>case when s.failure is null then %s else 300 end)<=now())
          order by s.attempted nulls first""",
            (deployment.settings(c)["sync_seconds"],),
        ).fetchall()
    for row in rows:
        t = row["tenant_id"]
        if not cache.exists("binding:lock:" + t):
            start(t, row["owner_id"], "refresh")
            break
