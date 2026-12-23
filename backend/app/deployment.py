"""Canonical public endpoints and persistent sync clocks. Never derive URLs from request headers."""

import re
from ipaddress import ip_address
from urllib.parse import urlsplit

from .core import base, cache, db, env, number, one, web


def normalize(value):
    if (
        not value
        or len(value) > 512
        or not re.fullmatch(r"https?://[a-zA-Z0-9.:-]+(?:/[a-zA-Z0-9_~-]+)*/?", value)
    ):
        raise ValueError("Invalid API base")
    u = urlsplit(value)
    host = u.hostname or ""
    if (
        not host
        or len(host) > 253
        or u.netloc.endswith(":")
        or u.port == 0
        or any(
            not re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in host.split(".")
        )
    ):
        raise ValueError("Invalid hostname")
    if re.fullmatch("[0-9.]+", host):
        ip_address(host)
    if u.scheme == "http" and host != "localhost":
        try:
            addr = ip_address(host)
        except ValueError:
            raise ValueError("Public domains require HTTPS") from None
        if not (addr.is_private and not addr.is_unspecified and not addr.is_link_local):
            raise ValueError("Public addresses require HTTPS")
    port = "" if u.port in (None, 443 if u.scheme == "https" else 80) else f":{u.port}"
    return f"{u.scheme}://{host}{port}" + u.path.rstrip("/")


def origin(url):
    u = urlsplit(url)
    return u.scheme + "://" + u.netloc


def entries(key):
    return [normalize(v.strip()) for v in env.get(key, "").split(",") if v.strip()]


default_url = normalize(
    env.get("PUBLIC_API_URL")
    or env.get("UI_API_URL")
    or env.get("PUBLIC_WEB_URL")
    or base
)
allowed = list(dict.fromkeys([default_url, *entries("API_BASE_ALLOWLIST")]))
ui = normalize(
    env.get("PUBLIC_WEB_URL")
    or (origin(default_url) if env.get("PUBLIC_API_URL") else web)
)
origins = list(
    dict.fromkeys([origin(x) for x in [ui, *allowed, *entries("CORS_ORIGINS")]])
)
hosts = list(
    {urlsplit(x).hostname for x in origins}
    | {"127.0.0.1", "localhost"}
    | ({"testserver"} if env.get("TEST_STACK") == "lumina-spec" else set())
)
interval = number("SYNC_SECONDS", 21600)
if not 60 <= interval <= 604800:
    raise ValueError("Invalid SYNC_SECONDS")
remote = any(urlsplit(x).hostname not in ("localhost", "127.0.0.1") for x in origins)
if any(
    urlsplit(x).hostname not in ("localhost", "127.0.0.1")
    for x in [ui, *entries("CORS_ORIGINS")]
) and any(urlsplit(x).hostname in ("127.0.0.1", "localhost") for x in allowed):
    raise ValueError("Set PUBLIC_API_URL for remote deployments")
if env.get("UI_API_URL") and normalize(env["UI_API_URL"]) not in allowed:
    raise ValueError("UI_API_URL must be trusted")
secure = env.get("COOKIE_SECURE") == "true" or default_url.startswith("https://")
same_site = env.get("COOKIE_SAMESITE", "lax" if remote else "strict").lower()
if same_site not in ("strict", "lax", "none") or (same_site == "none" and not secure):
    raise ValueError("Invalid cookie configuration")


def settings(c):
    r = one(c, "select api_url,sync_seconds,version from deployment")
    url = r["api_url"]
    return dict(
        api_url=url if url in allowed else default_url,
        sync_seconds=r["sync_seconds"] or interval,
        version=r["version"],
    )


def external():
    with db() as c:
        return settings(c)["api_url"]


def record(scope, failure=None):
    with db() as c:
        c.execute(
            """insert into sync_clock(scope,attempted,succeeded,failure)
          values(%s,now(),case when %s::text is null then now() end,%s)
          on conflict(scope) do update set attempted=now(),succeeded=coalesce(excluded.succeeded,sync_clock.succeeded),failure=excluded.failure""",
            (scope, failure, failure),
        )


def clock(c, tenant=None):
    scope = "user:" + tenant if tenant else "catalog"
    busy = "binding:lock:" + tenant if tenant else "catalog:busy"
    row = one(
        c,
        """select attempted as last_attempt,succeeded as last_success,failure,
       due as next_at, greatest(0,ceil(extract(epoch from due-now())))::int as next_seconds
       from (select *,attempted+make_interval(secs=>case when failure is null then %s else 300 end) due from sync_clock where scope=%s) x""",
        settings(c)["sync_seconds"],
        scope,
    )
    if not row:
        row = dict(
            last_attempt=None,
            last_success=None,
            failure=None,
            next_at=None,
            next_seconds=None,
        )
    row["status"] = (
        "running"
        if cache.exists(busy)
        else row["failure"] or ("ready" if row["last_success"] else "idle")
    )
    return row


def due(scope):
    with db() as c:
        return not one(
            c,
            """select 1 from sync_clock where scope=%s and attempted+make_interval(secs=>case when failure is null then %s else 300 end)>now()""",
            scope,
            settings(c)["sync_seconds"],
        )
