import json
import random
import sys
import time
from datetime import datetime, timezone

from . import policy
from .connections import client_for, due
from .core import (
    cache,
    cipher,
    data,
    db,
    limit,
    log,
    mock,
    mode,
    number,
    one,
)
from .providers import Fault
from .storage import deliver, store

queues = {
    "QUEUED": "submit",
    "RUNNING": "poll",
    "DOWNLOADING": "asset",
    "DOWNLOAD_RETRY": "asset",
}
final = {"FAILED", "SUCCEEDED"}


def schedule(c, t):
    c.execute(
        "insert into outbox_events(task_id,version,due) values(%s,%s,%s) on conflict(task_id) do update set version=excluded.version,due=excluded.due,sent_at=null,attempts=0",
        (t["id"], t["version"], t["next_poll_at"]),
    )


def change(c, t, state, reason=None, delay=0, hold=False, **extra):
    allowed = {
        "provider_task_id",
        "provider_status",
        "source",
        "result_object_key",
        "result_keys",
        "submitted_at",
        "retry_count",
        "upstream_log_id",
        "polls",
    }
    assert set(extra) <= allowed
    cols = "".join(", " + key + "=%s" for key in extra)
    failed = state in (
        "FAILED",
        "SUBMISSION_UNKNOWN",
        "REVIEW",
        "DOWNLOAD_FAILED",
        "DOWNLOAD_RETRY",
    )
    row = one(
        c,
        f"""update generation_tasks set status=%s,version=version+1,updated_at=now(),next_poll_at=now()+%s*interval '1 second',
    lease=case when %s then now()+interval '150 seconds' end,error_code=%s,error_message=%s,
    completed_at=case when %s then now() end {cols} where id=%s and version=%s returning *""",
        state,
        delay,
        hold,
        reason if failed else None,
        reason.replace("_", " ").capitalize() if reason and failed else None,
        state in final,
        *extra.values(),
        t["id"],
        t["version"],
    )
    if not row:
        return
    c.execute(
        "insert into task_events(task_id,status,reason) values(%s,%s,%s)",
        (t["id"], state, reason),
    )
    c.execute("delete from outbox_events where task_id=%s", (t["id"],))
    if state in queues and not hold:
        schedule(c, row)
    if (
        state == "FAILED"
        and not row["provider_task_id"]
        and t["status"] != "SUBMISSION_UNKNOWN"
    ):
        c.execute("update usage_records set reserved=0 where task_id=%s", (t["id"],))
    if state in final:
        c.execute(
            "update usage_records set elapsed=extract(epoch from now()-%s) where task_id=%s",
            (row["created_at"], t["id"]),
        )
    log(
        task_id=t["id"],
        tenant_id=t["tenant_id"],
        request_id=t["request_id"],
        state=state,
        error_code=reason if failed else None,
        upstream_log_id=row["upstream_log_id"],
    )
    return row


def recover(c):
    for t in c.execute(
        """select * from generation_tasks where lease<now() and provider_id=%s order by lease limit 30 for update skip locked""",
        (mode,),
    ).fetchall():
        next_state = (
            "RUNNING"
            if t["provider_task_id"]
            else "SUBMISSION_UNKNOWN"
            if t["status"] == "SUBMITTING"
            else "QUEUED"
        )
        if t["source"]:
            next_state = "DOWNLOAD_RETRY"
        change(c, t, next_state, "LEASE_EXPIRED")


def dispatch():
    with db() as c:
        recover(c)
        rows = c.execute(
            """with ranked as (select o.task_id,t.status,row_number() over(partition by tenant_id order by due) as rank
        from outbox_events o join generation_tasks t on t.id=o.task_id where due<=now() and t.provider_id=%s and t.lease is null)
        select o.*,r.status from ranked r join outbox_events o using(task_id) order by r.rank,o.due limit 40 for update of o skip locked""",
            (mode,),
        ).fetchall()
        for r in rows:
            q = queues[r["status"]]
            if cache.llen(q) >= number("MAX_QUEUE", 200):
                continue
            cache.rpush(q, f"{r['task_id']}:{r['version']}")
            c.execute(
                "update outbox_events set sent_at=now(),due=now()+interval '8 seconds',attempts=attempts+1 where task_id=%s",
                (r["task_id"],),
            )


def authorized(c, t):
    return one(
        c,
        """select a.active_limit,s.raw from tenants a join provider_credentials b on a.id=b.tenant_id
    join providers p on p.id=b.provider_id join visible_models m on m.provider_id=p.id and m.tenant_id=a.id join model_schema_versions s on s.model_id=m.id and s.version=m.version
    where a.enabled and b.enabled and p.enabled and m.enabled and a.id=%s and b.ref=%s and p.id=%s and m.id=%s and m.version=%s
    and (%s::text is null or exists(select from api_keys where id=%s and tenant_id=a.id and not revoked and expires_at>now() and m.id=any(models)))""",
        t["tenant_id"],
        t["credential_ref"],
        mode,
        t["model_id"],
        t["model_schema_version"],
        t["api_key_id"],
        t["api_key_id"],
    )


def claim(msg, queue):
    tid, v = msg.split(":")
    with db() as c:
        if queue == "submit":
            g = policy.gate(c)
        t = one(
            c,
            "select * from generation_tasks where id=%s and version=%s and provider_id=%s and lease is null and next_poll_at<=now() for update skip locked",
            tid,
            int(v),
            mode,
        )
        if not t or queues.get(t["status"]) != queue:
            return

        def defer():
            c.execute(
                "update outbox_events set due=now()+interval '1 second' where task_id=%s",
                (tid,),
            )

        if queue == "submit":
            if t["provider_task_id"]:
                change(c, t, "RUNNING", "RECOVERED_ID")
                return
            if (datetime.now(timezone.utc) - t["created_at"]).total_seconds() > 3600:
                change(c, t, "FAILED", "QUEUE_EXPIRED")
                return
            reason = policy.denial(c, {k: v for k, v in t.items() if k != "version"}, g)
            if reason:
                change(c, t, "FAILED", reason)
                return
            u = policy.principal(c, t["user_id"], t["tenant_id"])
            a = authorized(c, t)
            if not a:
                change(c, t, "FAILED", "ACCESS_CHANGED")
                return
            c.execute("select pg_advisory_xact_lock(93782)")
            counts = one(
                c,
                """select count(*) as total,count(*) filter(where tenant_id=%s) as own from generation_tasks
            where status in ('PREPARING','SUBMITTING','RUNNING','SUBMISSION_UNKNOWN','REVIEW')""",
                t["tenant_id"],
            )
            if (
                counts["total"] >= number("ACTIVE_LIMIT", 8)
                or policy.usage(c, u["id"])["active"] >= u["concurrency"]
                or counts["own"] >= a["active_limit"]
                or not limit("submit", number("SUBMIT_RPS", 3))
            ):
                return defer()
            return change(c, t, "PREPARING", hold=True)
        if queue == "poll" and not limit("poll", number("POLL_RPS", 12)):
            return defer()
        if queue == "asset":
            c.execute("select pg_advisory_xact_lock(93783)")
            if one(
                c,
                "select count(*) n from generation_tasks where status='DOWNLOADING' and lease is not null",
            )["n"] >= number("DOWNLOAD_LIMIT", 2):
                return defer()
            return change(c, t, "DOWNLOADING", hold=True)
        c.execute(
            "update generation_tasks set lease=now()+interval '150 seconds',version=version+1 where id=%s returning *",
            (tid,),
        )
        t = c.fetchone()
        c.execute("delete from outbox_events where task_id=%s", (tid,))
        return t


def move(t, *args, **kwargs):
    with db() as c:
        return change(c, t, *args, **kwargs)


def submit(t):
    try:
        with policy.bind(t), client_for(t["tenant_id"]) as client:
            return submit_for(t, client)
    except Fault as exc:
        move(t, "FAILED", exc.code)


def submit_for(t, provider):
    try:
        private = json.loads(cipher.decrypt(t["private_input"]))
        p = t["request_payload"]
        if p["scenario"] == "upload_failure":
            raise Fault("UPLOAD_FAILED")
        if mock:
            for asset in p["reference_assets"]:
                with db() as c:
                    row = one(
                        c,
                        "select * from media_assets where id=%s and tenant_id=%s and not expired",
                        asset,
                        t["tenant_id"],
                    )
                    if not row:
                        raise Fault("ASSET_EXPIRED")
                    with policy.execution(t):
                        sid = provider.prepare_resources(
                            store.path(t["tenant_id"], row["object_key"])
                        )
                    c.execute(
                        "update media_assets set store_id=%s,credential_ref=%s where id=%s",
                        (cipher.encrypt(sid.encode()), t["credential_ref"], asset),
                    )
                    p = {**p, "store_id": sid}
            inputs = p
        else:
            t["approval_until"] = private["until"]
            account = provider.health_check()
            inputs = private["mapped"]
            if (
                private.get("parent_id")
                and provider.draft_id(private["parent_id"], inputs["mode"])
                != inputs["inputs"]["draft_task_id"]
            ):
                raise Fault("DRAFT_CHANGED")
            if (
                time.time() > private["until"]
                or account != private["account"]
                or provider.estimate_usage(inputs)["estimate"] != private["estimate"]
            ):
                raise Fault("APPROVAL_EXPIRED")
        with db() as c:
            reason = policy.denial(c, t, policy.gate(c))
            if reason:
                raise Fault(reason)
            if not authorized(c, t):
                raise Fault("ACCESS_CHANGED")
            t = change(c, t, "SUBMITTING", hold=True)
        if not t:
            return
    except Exception as e:
        if t:
            move(t, "FAILED", getattr(e, "code", "PREPARE_FAILED"))
        return
    try:
        if not mock:
            t["approval_until"] = private["until"]
        with policy.bind(t):
            if mock:
                with policy.execution(t):
                    r = provider.submit_task(inputs)
            else:
                r = provider.submit_task(inputs)
        if not r.task_id:
            raise Fault("MISSING_ID", ambiguous=True)
        move(
            t,
            "RUNNING",
            provider_task_id=r.task_id,
            provider_status=r.state,
            submitted_at=datetime.now(timezone.utc),
            upstream_log_id=r.log_id,
            delay=0.7 if mock else 0,
        )
    except Exception as e:
        move(
            t,
            "SUBMISSION_UNKNOWN" if getattr(e, "ambiguous", True) else "FAILED",
            getattr(e, "code", "SUBMISSION_INTERRUPTED"),
        )


def work(msg, queue):
    t = claim(msg, queue)
    if not t:
        return
    if queue == "submit":
        return submit(t)
    n = t["retry_count"] + 1
    try:
        if queue == "asset":
            raw = cipher.decrypt(t["source"]).decode()
            urls = json.loads(raw) if raw.startswith("[") else [raw]
            keys = []
            try:
                for url in urls:
                    keys.append(deliver(t, url))
                    with db() as c:
                        c.execute(
                            "update generation_tasks set lease=now()+interval '150 seconds' where id=%s and version=%s",
                            (t["id"], t["version"]),
                        )
            except Exception:
                for key in keys:
                    store.delete(t["tenant_id"], key)
                raise
            move(t, "SUCCEEDED", result_object_key=keys[0], result_keys=keys)
            return
        with client_for(t["tenant_id"]) as client:
            r = client.query_task(t)
        fields = dict(
            provider_status=r.state,
            upstream_log_id=r.log_id or t["upstream_log_id"],
            polls=t["polls"] + 1,
            retry_count=0,
        )
        if r.video or r.urls:
            if r.media != t["media"]:
                raise Fault("OUTPUT_MISMATCH")
            move(
                t,
                "DOWNLOADING",
                source=cipher.encrypt(json.dumps(r.urls or [r.video]).encode()),
                **fields,
            )
        elif r.state == "failed":
            move(t, "FAILED", "UPSTREAM_FAILED", **fields)
        elif t["polls"] >= 240:
            move(t, "REVIEW", "POLL_LIMIT", **fields)
        else:
            move(
                t,
                "RUNNING",
                delay=(0.9 if mock else min(30, 3 * 1.3 ** min(t["polls"], 10)))
                + random.random() * 0.2,
                **fields,
            )
    except Exception as e:
        again = n < 3 and getattr(e, "retry", False)
        state = (
            ("DOWNLOAD_RETRY" if again else "DOWNLOAD_FAILED")
            if queue == "asset"
            else ("RUNNING" if again else "REVIEW")
        )
        move(
            t,
            state,
            getattr(e, "code", "IO_ERROR"),
            delay=2 ** (n - 1) + random.random(),
            retry_count=n,
        )


def cleanup():
    with db() as c:
        for a in c.execute(
            """select a.* from media_assets a join tenants t on a.tenant_id=t.id where not expired and a.created_at<now()-t.retention*interval '1 day' and not exists(select 1 from generation_tasks g where g.completed_at is null and g.request_payload->'reference_assets' ? a.id) limit 100"""
        ).fetchall():
            store.delete(a["tenant_id"], a["object_key"])
            c.execute(
                "update media_assets set expired=true,store_id=null where id=%s",
                (a["id"],),
            )
        for t in c.execute(
            """select g.* from generation_tasks g join tenants t on g.tenant_id=t.id where g.private_input is not null and g.completed_at<now()-t.retention*interval '1 day' limit 100"""
        ).fetchall():
            if t["result_object_key"]:
                for key in t["result_keys"] or [t["result_object_key"]]:
                    store.delete(t["tenant_id"], key)
            c.execute(
                "update generation_tasks set private_input=null,source=null,result_object_key=null,result_keys='{}' where id=%s",
                (t["id"],),
            )
    # Only remove unreferenced objects with gateway-generated names after a grace period.
    for path in data.glob("*/*"):
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_mtime > time.time() - 86400
        ):
            continue
        try:
            store.path(path.parent.name, path.name)
        except Fault:
            continue
        with db() as c:
            if not one(
                c,
                "select 1 from media_assets where object_key=%s union all select 1 from generation_tasks where result_object_key=%s or %s=any(result_keys)",
                path.name,
                path.name,
                path.name,
            ):
                path.unlink(missing_ok=True)


def main(q):
    from .registry import start_sync

    check = 0
    last = 0
    while True:
        try:
            cache.set("heartbeat:" + q, str(time.time()), ex=155)
            if q == "dispatch":
                dispatch()
                if time.time() - check > 30:
                    start_sync()
                    due()
                    check = time.time()
                if time.time() - last > 300:
                    cleanup()
                    last = time.time()
                time.sleep(0.22)
            else:
                item = cache.blpop(q, timeout=1)
                if item:
                    work(item[1], q)
        except Exception as e:
            log(worker=q, error_code=type(e).__name__)
            time.sleep(1)


if __name__ == "__main__":
    main(sys.argv[1])
