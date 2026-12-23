"""Shared admission and last-mile write control. Always lock gate before task rows."""

import time
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal

from .core import db, mock, number, one

in_execution = ContextVar("in_execution", default=False)
scope = ContextVar("write_scope", default=None)


def gate(c, exclusive=False):
    return one(
        c,
        "select enabled,epoch,changed_at from write_gate where singleton for "
        + ("update" if exclusive else "share"),
    )


def principal(c, user, tenant):
    return one(
        c,
        """select id,username,tenant_id,role,enabled,generate,playground,api,allowed_models,daily,monthly,concurrency,policy_version
        from users where id=%s and tenant_id=%s""",
        user,
        tenant,
    )


def usage(c, user):
    return one(
        c,
        """select
    coalesce(sum(coalesce(u.actual,u.reserved)) filter(where g.created_at>=date_trunc('day',now(),'UTC')),0) as today,
    coalesce(sum(coalesce(u.actual,u.reserved)) filter(where g.created_at>=date_trunc('month',now(),'UTC')),0) as month,
    count(*) filter(where g.status in ('PREPARING','SUBMITTING','RUNNING','SUBMISSION_UNKNOWN','REVIEW')) as active
    from generation_tasks g join usage_records u on g.id=u.task_id where g.user_id=%s
    and (g.created_at>=date_trunc('month',now(),'UTC') or g.completed_at is null)""",
        user,
    )


def quota(c, u, amount):
    x = usage(c, u["id"])
    for field, used in [("daily", "today"), ("monthly", "month")]:
        if u[field] is not None and x[used] + Decimal(str(amount)) > u[field]:
            return field.upper() + "_LIMIT"
    return None


def actor_scope(a, model=None):
    key = a["role"] == "key"
    return dict(
        tenant_id=a["tenant_id"],
        user_id=a["owner_id"] if key else a["id"],
        api_key_id=a["id"] if key else None,
        model_id=model,
    )


def denial(c, s, g):
    if not g["enabled"] or s.get("gate_epoch", g["epoch"]) != g["epoch"]:
        return "LIVE_READ_ONLY"
    u = principal(c, s["user_id"], s["tenant_id"])
    if not u or not u["enabled"] or not u["generate"]:
        return "USER_DISABLED"
    kid = s["api_key_id"]
    if not u["api" if kid else "playground"]:
        return "CHANNEL_DISABLED"
    mid = s["model_id"]
    if mid and u["allowed_models"] is not None and mid not in u["allowed_models"]:
        return "MODEL_UNAVAILABLE"
    if kid and not one(
        c,
        """select 1 from api_keys where id=%s and tenant_id=%s and owner_id=%s and enabled
        and not revoked and expires_at>clock_timestamp() and (%s::text is null or %s=any(models))""",
        kid,
        s["tenant_id"],
        u["id"],
        mid,
        mid,
    ):
        return "ACCESS_CHANGED"
    if mid and not one(
        c,
        """select 1 from visible_models m join providers p on m.provider_id=p.id join tenants t on t.id=m.tenant_id
       where t.enabled and p.enabled and m.enabled and m.tenant_id=%s and m.id=%s and (%s::text is null or m.version=%s)""",
        s["tenant_id"],
        mid,
        s.get("model_schema_version"),
        s.get("model_schema_version"),
    ):
        return "ACCESS_CHANGED"
    if "version" in s:
        if not one(
            c,
            "select 1 from generation_tasks where id=%s and version=%s and status in ('PREPARING','SUBMITTING') and provider_task_id is null and lease>clock_timestamp() for share",
            s["id"],
            s["version"],
        ):
            return "ACCESS_CHANGED"
        if quota(c, u, 0):
            return "QUOTA_CHANGED"
        if usage(c, u["id"])["active"] > u["concurrency"]:
            return "CONCURRENCY_CHANGED"
    return None


@contextmanager
def bind(s):
    token = scope.set(s)
    try:
        yield
    finally:
        scope.reset(token)


@contextmanager
def execution(s=None):
    from .providers import Fault

    s = s or scope.get()
    if not s:
        raise Fault("LIVE_READ_ONLY")
    with db() as c:
        reason = denial(c, s, gate(c))
        if reason:
            raise Fault(reason)
        if s.get("approval_until", float("inf")) <= time.time():
            raise Fault("APPROVAL_EXPIRED")
        token = in_execution.set(True)
        try:
            yield
        finally:
            in_execution.reset(token)


def capacity():
    return number("ACTIVE_LIMIT", 8 if mock else 1)
