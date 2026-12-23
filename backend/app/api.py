import hmac
import json
import mimetypes
import re
import secrets
import shutil
import time
from copy import deepcopy
from typing import Annotated, Literal

from argon2.exceptions import VerificationError
from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from prometheus_client import Counter, Histogram, generate_latest
from psycopg import Error as PGError
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from redis import RedisError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import connections, deployment, policy, responses
from .catalog import MEDIA, mapped, request_contract, validate_inputs
from .core import (
    audit,
    cache,
    canonical,
    cipher,
    data,
    db,
    env,
    limit,
    log,
    mock,
    mode,
    number,
    one,
    sign,
    uid,
)
from .jobs import change, schedule
from .providers import Fault, identifier, provider
from .registry import create_user, passwords, start_sync
from .storage import save_media, store

app = FastAPI(
    title="Lumina API Gateway",
    responses=responses.errors,
    version="0.5.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    redirect_slashes=False,
    description="Tenant-scoped asynchronous video, image and audio jobs. Console sessions require X-CSRF. Live creation requires a one-use approval.",
)
origins = deployment.origins


@app.get("/openapi.json", include_in_schema=False)
def public_schema():
    return {**app.openapi(), "servers": [{"url": deployment.external()}]}


@app.get("/docs", include_in_schema=False)
@app.get("/swagger", include_in_schema=False)
def swagger():
    from fastapi.openapi.docs import get_swagger_ui_html

    return get_swagger_ui_html(
        openapi_url=deployment.external() + "/openapi.json",
        title="Lumina Gateway API",
        swagger_ui_parameters={"validatorUrl": None},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "X-CSRF",
        "X-Approval",
        "X-Gateway-Key-Id",
        "Idempotency-Key",
    ],
)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=deployment.hosts, www_redirect=False
)
latency = Histogram("gateway_http_seconds", "API latency", ["status"])
limited = Counter("gateway_throttled", "Rejected requests")


def fail(code, status=422):
    raise HTTPException(status, code)


def error(r, code, status):
    return JSONResponse(
        {
            "error": dict(
                code=code,
                message=code.replace("_", " ").capitalize(),
                retryable=status in (429, 503),
            ),
            "request_id": r.state.rid,
        },
        status,
        headers={"Retry-After": "60"} if status == 429 else {},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(r, e):
    return error(r, e.detail, e.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(r, e):
    return error(r, "INVALID_REQUEST", 422)


@app.exception_handler(Fault)
async def fault(r, e):
    return error(r, e.code, 422)


@app.middleware("http")
async def instrument(r: Request, call_next):
    now = time.monotonic()
    r.state.rid = uid("req_")
    try:
        size = r.headers.get("content-length", "0")
        if r.headers.get("origin") and r.headers["origin"] not in origins:
            res = error(r, "ORIGIN_DENIED", 403)
        elif (
            "transfer-encoding" in r.headers
            or not size.isdigit()
            or int(size) > (8500000 if r.url.path == "/v1/assets" else 65536)
        ):
            res = error(r, "REQUEST_TOO_LARGE", 413)
        else:
            res = await call_next(r)
    except (PGError, RedisError):
        res = error(r, "DEPENDENCY_UNAVAILABLE", 503)
    except Exception as e:
        log(request_id=r.state.rid, error_code=type(e).__name__)
        res = error(r, "INTERNAL_ERROR", 500)
    elapsed = time.monotonic() - now
    latency.labels(res.status_code).observe(elapsed)
    if res.status_code == 429:
        limited.inc()
    res.headers.update(
        {
            "X-Request-ID": r.state.rid,
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    log(
        request_id=r.state.rid,
        tenant_id=getattr(r.state, "tenant", None),
        status=res.status_code,
        latency=elapsed,
    )
    return res


@app.get("/health")
def health():
    return {
        "status": "up",
        "mode": mode,
        "registration": env.get("ALLOW_REGISTRATION", "1") == "1",
    }


@app.get("/ready")
def ready():
    deps = {}
    try:
        with db() as c:
            deps["postgres"] = bool(
                one(c, "select id from providers where id=%s", mode)
            )
    except Exception:
        deps["postgres"] = False
    try:
        deps["redis"] = cache.ping()
        for q in ["dispatch", "submit", "poll", "asset"]:
            deps[q] = bool(cache.get("heartbeat:" + q))
    except Exception:
        deps["redis"] = False
    return JSONResponse(deps, 200 if all(deps.values()) else 503)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Login(BaseModel):
    username: str = Field(max_length=80)
    password: str = Field(max_length=256)


cookie = "lg_" + mode
dev_password_hash = None
if (
    not deployment.remote
    and env.get("LOCAL_MAC") == "1"
    and env.get("LOCAL_ADMIN") == "1"
):
    from .core import local

    dev_password_hash = passwords.hash((local / "dev-admin").read_text().strip())


@app.post("/admin/login")
def login(p: Login, r: Request, response: Response):
    if not limit("login:" + r.client.host, 20, 60):
        fail("TOO_MANY_ATTEMPTS", 429)
    with db() as c:
        u = one(c, "select * from users where username=%s", p.username)
        try:
            if not u or not u["enabled"]:
                fail("LOGIN_FAILED", 401)
            expected = u["password_hash"]
            if dev_password_hash and u["username"] == "admin":
                if not same_mac(r):
                    fail("LOGIN_FAILED", 401)
                expected = dev_password_hash
            if not passwords.verify(expected, p.password):
                fail("LOGIN_FAILED", 401)
        except VerificationError:
            fail("LOGIN_FAILED", 401)
        audit(c, u, "login", rid=r.state.rid)
    session = secrets.token_urlsafe(40)
    cache.setex("session:" + sign(session), 28800, u["id"])
    response.set_cookie(
        cookie,
        session,
        max_age=28800,
        httponly=True,
        samesite=deployment.same_site,
        secure=deployment.secure,
    )
    return dict(csrf=sign("csrf" + session))


bearer = HTTPBearer(auto_error=False)


def auth(
    r: Request, token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
):
    with db() as c:
        if r.headers.get("authorization"):
            if not token:
                fail("INVALID_KEY", 401)
            a = one(
                c,
                """update api_keys set last_used=now(),requests=requests+1 where digest=%s and enabled and not revoked and expires_at>now()
             returning id,tenant_id,owner_id,models,rpm,'key' as role""",
                sign(token.credentials),
            )
        else:
            s = r.cookies.get(cookie, "")
            user = cache.get("session:" + sign(s)) if s else None
            a = one(c, "select id,role,tenant_id,username from users where id=%s", user)
            if a:
                a["csrf"] = sign("csrf" + s)
                if r.method != "GET" and not hmac.compare_digest(
                    r.headers.get("X-CSRF", "").encode(), a["csrf"].encode()
                ):
                    fail("CSRF", 403)
        if not a:
            fail("UNAUTHORIZED", 401)
        user = policy.principal(c, a.get("owner_id", a["id"]), a["tenant_id"])
        if not user or not user["enabled"]:
            fail("USER_DISABLED", 403)
        allowed = user["allowed_models"]
        if allowed is not None:
            a["models"] = [mid for mid in a.get("models", allowed) if mid in allowed]
        tenant = one(c, "select * from tenants where id=%s and enabled", a["tenant_id"])
        if not tenant:
            fail("TENANT_DISABLED", 403)
        r.state.tenant = a["tenant_id"]
        if not all(
            [
                limit("global-s", number("GLOBAL_RPS", 60)),
                limit("global-m", number("GLOBAL_RPM", 1200), 60),
                limit(mode, number("PROVIDER_RPM", 900), 60),
                limit("tenant" + tenant["id"], tenant["rpm"], 60),
                limit(a["id"], a.get("rpm", tenant["rpm"]), 60),
            ]
        ):
            fail("RATE_LIMITED", 429)
        a["settings"] = tenant
        if a["role"] != "key":
            a["owner"] = bool(
                one(
                    c,
                    "select 1 from connections where tenant_id=%s and owner_id=%s",
                    a["tenant_id"],
                    a["id"],
                )
            )
        return a


Actor = Annotated[dict, Depends(auth)]


def admin(a: Actor):
    if a["role"] != "admin":
        fail("ADMIN_REQUIRED", 403)
    return a


Admin = Annotated[dict, Depends(admin)]


class Signup(Strict):
    username: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{2,47}$")
    password: str = Field(min_length=12, max_length=128)


@app.post("/admin/register", status_code=201)
def register(p: Signup, r: Request, response: Response):
    if env.get("ALLOW_REGISTRATION", "1") != "1":
        fail("REGISTRATION_DISABLED", 403)
    if not limit("register:" + r.client.host, 10, 600):
        fail("REGISTRATION_LIMIT", 429)
    if p.username.lower() == "admin":
        fail("USERNAME_TAKEN", 409)
    tenant = uid("personal_")
    try:
        with db() as c:
            user = create_user(c, p.username, p.password, tenant)
            if mock:
                c.execute(
                    "insert into connections(tenant_id,owner_id,revision) values(%s,%s,%s)",
                    (tenant, user, uid()),
                )
            c.execute("update tenants set name=%s where id=%s", (p.username, tenant))
    except UniqueViolation:
        fail("USERNAME_TAKEN", 409)
    return login(Login(username=p.username, password=p.password), r, response)


def owner(a: Actor):
    if a["role"] == "key" or not (a["role"] == "admin" or a.get("owner")):
        fail("OWNER_REQUIRED", 403)
    return a


Owner = Annotated[dict, Depends(owner)]


def same_mac(r):
    return (
        not deployment.remote
        and env.get("LOCAL_MAC") == "1"
        and r.client.host in ("127.0.0.1", "::1")
        and not any(
            k in r.headers for k in ("forwarded", "x-forwarded-for", "x-real-ip")
        )
    )


@app.get("/admin/connection")
def binding(a: Owner, r: Request):
    tenant = a["tenant_id"]
    with db() as c:
        row = connections.connection(c, tenant)
        counts = c.execute(
            """select s.normalized->>'media' as media,count(*) n from visible_models v join model_schema_versions s on v.id=s.model_id and v.version=s.version where v.tenant_id=%s and v.enabled group by 1""",
            (tenant,),
        ).fetchall()
    busy = bool(cache.exists("binding:lock:" + tenant))
    system = row is None and tenant == "local"
    name = row and row["display_name"]
    balance = row and row["balance"]
    status = cache.get("binding:status:" + tenant)
    if system and not mock and not busy:
        cached = cache.get("binding:legacy")
        if cached:
            name, balance = json.loads(cached)
        else:
            try:
                provider.health_check()
                name, balance = connections.summary(provider)
                cache.setex("binding:legacy", 120, canonical([name, balance]))
            except Fault as exc:
                status = exc.code
    return dict(
        connected=bool((system and (mock or name)) or row and row["account"]),
        system=system,
        display_name=name,
        balance=balance,
        refreshed_at=row and row["refreshed_at"],
        busy=busy,
        status=status,
        counts={x["media"]: x["n"] for x in counts},
        web=not mock and same_mac(r),
        official_url="https://ai.byteplus.com/lumina/en/keys",
    )


class Connect(Strict):
    method: Literal["web", "key", "refresh", "mock"]
    api_key: SecretStr | None = None


@app.post("/admin/connection", status_code=202)
def connect(p: Connect, a: Owner, r: Request):
    if not limit("bind:" + a["id"], 6, 300):
        fail("BIND_LIMIT", 429)
    if (mock and p.method not in ("mock", "refresh")) or (
        not mock and p.method == "mock"
    ):
        fail("INVALID_PROVIDER")
    if p.method == "web" and not same_mac(r):
        fail("LOCAL_BROWSER_REQUIRED", 403)
    key = p.api_key.get_secret_value().strip() if p.api_key else None
    if p.method == "key":
        if (
            not key
            or key.startswith("lg_")
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./+=-]{11,511}", key)
        ):
            fail("INVALID_LUMINA_KEY")
    elif key is not None:
        fail("INVALID_REQUEST")
    connections.start(a["tenant_id"], a["id"], p.method, key)
    with db() as c:
        audit(c, a, "binding." + p.method, "account", r.state.rid)
    return {"pending": True}


@app.delete("/admin/connection")
def unlink(a: Owner, r: Request):
    if cache.exists("binding:lock:" + a["tenant_id"]):
        fail("BINDING_BUSY", 409)
    connections.disconnect(a["tenant_id"], a["id"])
    with db() as c:
        audit(c, a, "binding.disconnect", "account", r.state.rid)
    return {"ok": True}


@app.get("/admin/me")
def me(a: Actor):
    if a["role"] == "key":
        fail("SESSION_REQUIRED", 403)
    with db() as c:
        g = policy.gate(c)
        return dict(
            **a,
            mode=mode,
            base=deployment.settings(c)["api_url"],
            writes=not policy.denial(c, policy.actor_scope(a), g),
            api_writes=bool(
                g["enabled"]
                and one(
                    c, "select api and generate as ok from users where id=%s", a["id"]
                )["ok"]
            ),
            gate=g,
        )


@app.post("/admin/logout")
def logout(a: Actor, r: Request, response: Response):
    cache.delete("session:" + sign(r.cookies.get(cookie, "")))
    response.delete_cookie(cookie)
    return {"ok": True}


def models(c, a, all_models=False, model_id=None):
    return c.execute(
        """select m.id,m.name,m.version,m.enabled,m.synced_at,s.normalized as schema,m.provider_id as provider
    from visible_models m join model_schema_versions s on s.model_id=m.id and m.version=s.version
    where m.tenant_id=%s and m.provider_id=%s and (m.enabled or %s)
    and (%s or m.id=any(%s)) and (%s::text is null or m.id=%s) order by m.id in ('mock-video','seedance-mini') desc,m.name,m.id""",
        (
            a["tenant_id"],
            mode,
            all_models,
            "models" not in a,
            a.get("models", []),
            model_id,
            model_id,
        ),
    ).fetchall()


@app.get("/v1/models", response_model=list[responses.ModelInfo], tags=["Client"])
def list_models(a: Actor):
    with db() as c:
        return models(c, a)


@app.get("/v1/models/{model_id}", response_model=responses.ModelInfo, tags=["Client"])
def get_model(model_id: str, a: Actor):
    with db() as c:
        return next(iter(models(c, a, model_id=model_id)), None) or fail(
            "MODEL_NOT_FOUND", 404
        )


@app.get("/v1/models/{model_id}/openapi.json", tags=["Client"])
def model_openapi(model_id: str, a: Actor):
    model = get_model(model_id, a)
    endpoint = model["schema"]["endpoint"]
    contract = request_contract(model)
    doc = public_schema()
    result = {
        **doc,
        "info": {"title": model["name"], "version": model["version"]},
        "paths": {},
    }
    for path in (
        endpoint,
        endpoint + "/{tid}",
        "/v1/generations/validate",
        "/v1/assets",
    ):
        result["paths"][path] = deepcopy(doc["paths"][path])
    for path in (endpoint, "/v1/generations/validate"):
        result["paths"][path]["post"]["requestBody"]["content"]["application/json"] = (
            contract
        )
    return result


@app.get("/admin/models")
def all_models(a: Admin):
    with db() as c:
        return models(c, a, True)


@app.post("/admin/sync")
def synchronize(a: Owner, r: Request):
    if a.get("owner"):
        connections.start(a["tenant_id"], a["id"], "refresh")
    elif not start_sync(True):
        fail("SYNC_BUSY", 409)
    with db() as c:
        audit(c, a, "models.sync", mode, r.state.rid)
    return {"requested": True}


@app.get("/admin/sync")
def sync_status(a: Owner):
    with db() as c:
        return deployment.clock(c, a["tenant_id"] if a.get("owner") else None)


class DeploymentUpdate(Strict):
    api_url: str = Field(max_length=512)
    sync_seconds: int = Field(strict=True, ge=60, le=604800)
    version: int


@app.get("/admin/deployment")
def deployment_config(a: Admin):
    platform(a)
    with db() as c:
        return dict(
            **deployment.settings(c), allowed=deployment.allowed, web=deployment.ui
        )


@app.patch("/admin/deployment")
def configure(p: DeploymentUpdate, a: Admin, r: Request):
    platform(a)
    try:
        url = deployment.normalize(p.api_url)
    except ValueError:
        fail("INVALID_BASE_URL")
    if url not in deployment.allowed:
        fail("UNTRUSTED_BASE_URL")
    with db() as c:
        if not one(
            c,
            "update deployment set api_url=%s,sync_seconds=%s,version=version+1 where version=%s returning version",
            url,
            p.sync_seconds,
            p.version,
        ):
            fail("STALE_SETTINGS", 409)
        audit(
            c,
            a,
            "deployment.update",
            canonical(dict(api_url=url, sync_seconds=p.sync_seconds)),
            r.state.rid,
        )
        return deployment.settings(c)


@app.get("/admin/models/{model_id}/versions")
def versions(model_id: str, a: Admin):
    with db() as c:
        return c.execute(
            "select version,created_at,normalized as schema from model_schema_versions where model_id=%s and (raw->>'workspace' is null or raw->>'workspace'=%s) order by created_at desc",
            (model_id, sign(a["tenant_id"])),
        ).fetchall()


@app.patch("/admin/models/{model_id}")
def toggle(model_id: str, enabled: bool, a: Admin, r: Request):
    platform(a)
    with db() as c:
        policy.gate(c, True)
        if not one(
            c,
            "update models set enabled=%s where id=%s and provider_id=%s returning id",
            enabled,
            model_id,
            mode,
        ):
            fail("MODEL_NOT_FOUND", 404)
        audit(
            c,
            a,
            "models.enable" if enabled else "models.disable",
            model_id,
            r.state.rid,
        )
    return {"ok": True}


class Key(Strict):
    name: str = Field(min_length=1, max_length=60)
    models: list[str] = Field(min_length=1, max_length=512)
    rpm: int = Field(default=60, ge=1, le=1200)
    days: int = Field(default=30, ge=1, le=365)


@app.post("/admin/keys", status_code=201)
def issue(p: Key, a: Owner, r: Request):
    raw = "lg_" + secrets.token_urlsafe(36)
    with db() as c:
        c.execute("select pg_advisory_xact_lock(82501)")
        policy.gate(c)
        u = policy.principal(c, a["id"], a["tenant_id"])
        if not u["enabled"] or not u["api"] or not u["generate"]:
            fail("CHANNEL_DISABLED", 403)
        if (
            u["allowed_models"] is not None and set(p.models) - set(u["allowed_models"])
        ) or set(p.models) - {m["id"] for m in models(c, a)}:
            fail("UNSUPPORTED_MODEL")
        kid = uid("key_")
        c.execute(
            "insert into api_keys(id,tenant_id,owner_id,name,prefix,digest,models,rpm,expires_at) values(%s,%s,%s,%s,%s,%s,%s,%s,now()+%s*interval '1 day')",
            (
                kid,
                a["tenant_id"],
                a["id"],
                p.name,
                raw[:10],
                sign(raw),
                p.models,
                p.rpm,
                p.days,
            ),
        )
        audit(c, a, "keys.create", kid, r.state.rid)
    return dict(key=raw, id=kid)


@app.get("/admin/keys")
def keys(a: Owner):
    with db() as c:
        return c.execute(
            "select id,name,prefix,models,rpm,expires_at,last_used,requests,revoked,enabled from api_keys where tenant_id=%s order by created_at desc",
            (a["tenant_id"],),
        ).fetchall()


@app.delete("/admin/keys/{kid}")
def revoke(kid: str, a: Owner, r: Request):
    with db() as c:
        policy.gate(c, True)
        if not one(
            c,
            "update api_keys set revoked=true where tenant_id=%s and id=%s returning id",
            a["tenant_id"],
            kid,
        ):
            fail("KEY_NOT_FOUND", 404)
        audit(c, a, "keys.revoke", kid, r.state.rid)
    return {"ok": True}


@app.post(
    "/v1/assets", status_code=201, response_model=responses.Uploaded, tags=["Client"]
)
def upload(file: UploadFile, a: Actor, r: Request):
    with db() as c:
        require_write(c, policy.actor_scope(a))
        return save_upload(file, a, r, c)


def save_upload(file, a, r, c):
    body = file.file.read(8388609)
    tid = a["tenant_id"]
    key, w, h, duration = save_media(tid, file.filename, file.content_type, body)
    asset = uid("ast_")
    c.execute(
        "insert into media_assets(id,tenant_id,object_key,mime,bytes,width,height,duration_s) values(%s,%s,%s,%s,%s,%s,%s,%s)",
        (asset, tid, key, file.content_type, len(body), w, h, duration),
    )
    audit(c, a, "asset.upload", asset, r.state.rid)
    return dict(id=asset, width=w, height=h, mode=mode)


@app.get("/v1/assets/{asset_id}", response_model=responses.AssetInfo, tags=["Client"])
def get_asset(asset_id: str, a: Actor):
    with db() as c:
        return one(
            c,
            "select id,mime,bytes,width,height,created_at from media_assets where id=%s and tenant_id=%s and not expired",
            asset_id,
            a["tenant_id"],
        ) or fail("ASSET_NOT_FOUND", 404)


class Generation(Strict):
    """Read schema.branches from GET /v1/models/{model_id}. Use the branch name as mode,
    put its fields in model_parameters and send schema_version. Asset slots take owned asset IDs.
    Legacy video requests may use top-level prompt, resolution, aspect_ratio, frames or duration.
    """

    model: str = Field(max_length=64)
    mode: str = Field(max_length=80)
    prompt: str | None = Field(
        default=None, min_length=1, max_length=1200, pattern=r"^[^\x00]+$"
    )
    resolution: str | None = None
    aspect_ratio: str | None = None
    duration: int | None = None
    frames: int | None = None
    reference_assets: list[str] = Field(default_factory=list, max_length=1)
    scenario: str = "success"
    model_parameters: dict = {}
    schema_version: str | None = None


def validate(c, p, a):
    m = next(iter(models(c, a, model_id=p["model"])), None)
    if not m:
        fail("MODEL_UNAVAILABLE")
    if p["schema_version"] and p["schema_version"] != m["version"]:
        fail("STALE_SCHEMA", 409)
    s = m["schema"]
    ids = p["reference_assets"]
    if p["mode"] in s["branches"]:
        if (
            ids
            or any(
                p[k] is not None
                for k in ("prompt", "resolution", "aspect_ratio", "frames", "duration")
            )
            or p["scenario"] != "success"
        ):
            fail("MIXED_INPUT")
        b = s["branches"][p["mode"]]
        ids = validate_inputs(b, p["model_parameters"])
        parent = b.get("workflow", {}).get("parent")
        if parent:
            row = one(
                c,
                """select provider_task_id from generation_tasks where id=%s and tenant_id=%s and model_id=%s and status='SUCCEEDED'
                    and result_object_key is not null and request_payload->>'mode'=%s""",
                p["model_parameters"]["draft_parent"],
                a["tenant_id"],
                m["id"],
                parent,
            )
            if not row:
                fail("DRAFT_NOT_FOUND", 404)
            m["parent_id"] = row["provider_task_id"]
    else:
        if not s["options"] or not p["prompt"]:
            fail("INVALID_MODE")
        provider.validate_request(p, s)
    assets = {}
    for aid in ids:
        assets[aid] = one(
            c,
            "select * from media_assets where id=%s and tenant_id=%s and not expired",
            aid,
            a["tenant_id"],
        ) or fail("ASSET_NOT_FOUND", 404)
    if p["mode"] in s["branches"]:
        mapped(s, p, assets)
    elif any(not a["mime"].startswith("image/") for a in assets.values()):
        fail("WRONG_MEDIA")
    return m, assets


@app.post("/v1/generations/validate", tags=["Client"])
def preview(body: Generation, a: Actor):
    with db() as c:
        m, assets = validate(c, body.model_dump(), a)
    return dict(
        valid=True,
        model=m["id"],
        version=m["version"],
        endpoint=m["schema"]["endpoint"],
        assets=len(assets),
        submitted=False,
    )


def require_write(c, s):
    g = policy.gate(c)
    reason = policy.denial(c, s, g)
    if reason:
        fail(reason, 403)
    s["gate_epoch"] = g["epoch"]
    return s


@app.post("/admin/estimate")
def estimate(body: Generation, a: Owner, r: Request):
    with db() as c:
        subject = a
        key_id = r.headers.get("X-Gateway-Key-Id")
        if key_id:
            subject = one(
                c,
                "select id,owner_id,tenant_id,models,'key' as role from api_keys where owner_id=%s and tenant_id=%s and id=%s",
                a["id"],
                a["tenant_id"],
                key_id,
            )
            if not subject:
                fail("KEY_NOT_FOUND", 404)
        s = require_write(c, policy.actor_scope(subject, body.model))
    with policy.bind(s), connections.client_for(a["tenant_id"]) as client:
        return estimate_for(body, subject, r, client)


def estimate_for(body, a, r, provider):
    if mock:
        fail("MOCK_NO_CREDITS")
    if not limit("estimate", 6, 60):
        fail("ESTIMATE_LIMIT", 429)
    p = body.model_dump()
    with db() as c:
        m, assets = validate(c, p, a)
        policy.scope.get()["model_schema_version"] = m["version"]
        account = one(
            c,
            "select raw->>'account' as account from model_schema_versions where model_id=%s and version=%s",
            m["id"],
            m["version"],
        )["account"]
    if provider.health_check() != account:
        fail("ACCOUNT_CHANGED", 403)
    schema = m["schema"]
    if schema["branches"].get(p["mode"], {}).get("billing") == "per_second":
        fail("QUOTA_UNCONFIRMED")
    stores = {}
    sid = None
    for asset in assets.values():
        sid = provider.prepare_resources(
            store.path(a["tenant_id"], asset["object_key"])
        )
        with db() as c:
            c.execute(
                "update media_assets set store_id=%s,credential_ref=%s where id=%s",
                (
                    cipher.encrypt(sid.encode()),
                    mode + "-" + a["tenant_id"],
                    asset["id"],
                ),
            )
        stores[asset["id"]] = sid
    inputs = (
        mapped(schema, p, assets, stores)
        if p["mode"] in schema["branches"]
        else provider.inputs(p, sid)
    )
    if "parent_id" in m:
        inputs["inputs"].pop("draft_parent")
        inputs["inputs"]["draft_task_id"] = provider.draft_id(
            m["parent_id"], inputs["mode"]
        )
    result = provider.estimate_usage(inputs)
    s = policy.scope.get()
    with db() as c:
        require_write(c, s)
        u = policy.principal(c, s["user_id"], s["tenant_id"])
        reason = policy.quota(c, u, result["estimate"])
        if reason:
            fail(reason, 429)
    token = uid("quote_")
    private = dict(
        epoch=s["gate_epoch"],
        user=s["user_id"],
        key=s["api_key_id"],
        mapped=inputs,
        parent_id=m.get("parent_id"),
        estimate=result["estimate"],
        account=account,
        until=time.time() + 600,
        hash=sign(canonical(p)),
        version=m["version"],
        tenant=a["tenant_id"],
    )
    cache.setex(sign(token), 600, cipher.encrypt(canonical(private).encode()).decode())
    with db() as c:
        audit(c, a, "live.estimate", m["id"], r.state.rid)
    return dict(**result, quote=token, invocations=1)


def present(t, public_base):
    d = {
        k: t[k]
        for k in (
            "id",
            "created_at",
            "updated_at",
            "completed_at",
            "request_id",
            "model_schema_version",
            "request_payload",
            "retry_count",
        )
    }
    d.update(
        media=t["media"],
        model=t["model_id"],
        mode=t["provider_id"],
        status=t["status"].lower(),
        error=None,
        output=None,
    )
    if t["error_code"]:
        d["error"] = dict(
            code=t["error_code"],
            message=t["error_message"],
            retryable=t["status"] == "DOWNLOAD_RETRY",
        )
    if (
        t["result_object_key"]
        and store.path(t["tenant_id"], t["result_object_key"]).is_file()
    ):
        expires = int(time.time()) + 300
        urls = []
        for i, _ in enumerate(t["result_keys"] or [t["result_object_key"]]):
            suffix = f":{i}" if i else ""
            sig = sign(f"{t['tenant_id']}:{t['id']}:{expires}" + suffix)
            urls.append(
                f"{public_base}/files/{t['id']}?expires={expires}&index={i}&sig={sig}"
            )
        d["output"] = dict(url=urls[0], urls=urls, expires=expires)
    return d


@app.post(
    "/v1/images/generations",
    status_code=202,
    response_model=responses.Video,
    tags=["Client"],
)
@app.post(
    "/v1/audio/generations",
    status_code=202,
    response_model=responses.Video,
    tags=["Client"],
)
@app.post(
    "/v1/videos/generations",
    status_code=202,
    response_model=responses.Video,
    tags=["Client"],
    summary="Queue one video or replay an idempotent request",
)
def create(
    body: Generation,
    a: Actor,
    r: Request,
    idempotency_key: Annotated[
        str | None, Header(pattern=r"^[A-Za-z0-9._:-]{1,128}$")
    ] = None,
    x_approval: Annotated[str | None, Header()] = None,
):
    p = body.model_dump()
    digest = sign(canonical(p))
    tenant = a["tenant_id"]
    with db() as c:
        c.execute("select pg_advisory_xact_lock(82501)")
        existing = one(
            c,
            "select * from generation_tasks where tenant_id=%s and idempotency_key=%s",
            tenant,
            idempotency_key,
        )
        if existing:
            if existing["user_id"] != a.get("owner_id", a["id"]) or existing[
                "api_key_id"
            ] != (a["id"] if a["role"] == "key" else None):
                fail("IDEMPOTENCY_CONFLICT", 409)
            if route_media(r) != existing["media"]:
                fail("WRONG_MEDIA")
            if "models" in a and existing["model_id"] not in a["models"]:
                fail("MODEL_UNAVAILABLE", 403)
            if digest != existing["request_hash"]:
                fail("IDEMPOTENCY_CONFLICT", 409)
            return present(existing, deployment.settings(c)["api_url"])
        m, assets = validate(c, p, a)
        media = m["schema"]["media"]
        if route_media(r) != media:
            fail("WRONG_MEDIA")
        subject = require_write(c, policy.actor_scope(a, m["id"]))
        if one(
            c, "select count(*) as n from generation_tasks where completed_at is null"
        )["n"] >= number("MAX_QUEUE", 200):
            fail("QUEUE_FULL", 429)
        private = {"prompt": p.pop("prompt"), "parameters": p["model_parameters"]}
        p["reference_assets"] = list(assets)
        p["model_parameters"] = {
            k: v for k, v in p["model_parameters"].items() if mock and k == "count"
        }
        if not mock:
            if not idempotency_key or not x_approval:
                fail("APPROVAL_REQUIRED", 403)
            value = cache.getdel(sign(x_approval))
            if not value:
                fail("QUOTE_EXPIRED", 403)
            private = json.loads(cipher.decrypt(value.encode()))
            if (private.get("epoch"), private.get("user"), private.get("key")) != (
                subject["gate_epoch"],
                subject["user_id"],
                subject["api_key_id"],
            ):
                fail("APPROVAL_MISMATCH", 403)
            if (private["tenant"], private["hash"], private["version"]) != (
                tenant,
                digest,
                m["version"],
            ):
                fail("APPROVAL_MISMATCH", 403)
        if not mock and (time.time() >= private["until"]):
            fail("QUOTE_EXPIRED", 403)
        user = policy.principal(c, subject["user_id"], tenant)
        cost = 1 if mock else private["estimate"]
        reason = policy.quota(c, user, cost)
        if reason:
            fail(reason, 429)
        tid = uid({"video": "vid_", "audio": "aud_", "image": "img_"}[media])
        kid = a["id"] if a["role"] == "key" else None
        row = one(
            c,
            """insert into generation_tasks(user_id,gate_epoch,id,tenant_id,api_key_id,provider_id,credential_ref,model_id,model_schema_version,request_payload,private_input,request_hash,idempotency_key,status,request_id,media)
        values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'QUEUED',%s,%s) returning *""",
            user["id"],
            subject["gate_epoch"],
            tid,
            tenant,
            kid,
            mode,
            mode + "-" + tenant,
            m["id"],
            m["version"],
            canonical(p),
            cipher.encrypt(canonical(private).encode()),
            digest,
            idempotency_key,
            r.state.rid,
            media,
        )
        schedule(c, row)
        c.execute("insert into task_events(task_id,status) values(%s,'QUEUED')", (tid,))
        c.execute(
            "insert into usage_records(task_id,tenant_id,api_key_id,estimate,reserved) values(%s,%s,%s,%s,%s)",
            (tid, tenant, kid, private.get("estimate"), cost),
        )
        audit(c, a, media + ".create", tid, r.state.rid)
        return present(row, deployment.settings(c)["api_url"])


def route_media(r):
    return next(
        (k for k, v in MEDIA.items() if r.url.path.startswith("/v1/" + v + "/")), ""
    )


@app.get("/v1/generations/{tid}", response_model=responses.Detail, tags=["Client"])
@app.get(
    "/v1/images/generations/{tid}", response_model=responses.Detail, tags=["Client"]
)
@app.get(
    "/v1/audio/generations/{tid}", response_model=responses.Detail, tags=["Client"]
)
@app.get(
    "/v1/videos/generations/{tid}", response_model=responses.Detail, tags=["Client"]
)
def task(tid: str, a: Actor, r: Request):
    with db() as c:
        t = one(
            c,
            "select * from generation_tasks where id=%s and tenant_id=%s",
            tid,
            a["tenant_id"],
        ) or fail("TASK_NOT_FOUND", 404)
        if (
            route_media(r)
            and t["media"] != route_media(r)
            or a["role"] == "key"
            and t["model_id"] not in a["models"]
        ):
            fail("TASK_NOT_FOUND", 404)
        return dict(
            **present(t, deployment.settings(c)["api_url"]),
            events=c.execute(
                "select status,reason,created_at from task_events where task_id=%s order by id",
                (tid,),
            ).fetchall(),
        )


@app.get("/v1/generations", response_model=responses.Listings, tags=["Client"])
@app.get("/v1/images/generations", response_model=responses.Listings, tags=["Client"])
@app.get("/v1/audio/generations", response_model=responses.Listings, tags=["Client"])
@app.get("/v1/videos/generations", response_model=responses.Listings, tags=["Client"])
def tasks(
    r: Request,
    a: Actor,
    page: int = Query(1, ge=1, le=100000),
    limit: int = Query(20, ge=1, le=100),
    status: str = "",
    q: str = Query("", max_length=100),
):
    with db() as c:
        rows = c.execute(
            """select * from generation_tasks where tenant_id=%s and (%s='' or media=%s) and (%s or model_id=any(%s)) and (%s='' or status=%s) and (strpos(id,%s)>0 or strpos(model_id,%s)>0 or strpos(request_id,%s)>0)
        order by created_at desc limit %s offset %s""",
            (
                a["tenant_id"],
                route_media(r),
                route_media(r),
                a["role"] != "key",
                a.get("models", []),
                status,
                status.upper(),
                q,
                q,
                q,
                limit + 1,
                (page - 1) * limit,
            ),
        ).fetchall()
        public_base = deployment.settings(c)["api_url"]
        return dict(
            items=[present(t, public_base) for t in rows[:limit]],
            more=len(rows) > limit,
            page=page,
        )


@app.get("/files/{tid}", include_in_schema=False)
def file(
    tid: str,
    expires: int,
    sig: Annotated[str, Query(pattern="^[a-f0-9]+$")],
    download: bool = False,
    index: int = Query(0, ge=0, le=31),
):
    with db() as c:
        t = one(
            c,
            "select tenant_id,result_object_key,result_keys from generation_tasks where id=%s and status='SUCCEEDED'",
            tid,
        )
    if (
        not t
        or not t["result_object_key"]
        or time.time() >= expires
        or index >= len(t["result_keys"] or [None])
        or not hmac.compare_digest(
            sig,
            sign(f"{t['tenant_id']}:{tid}:{expires}" + (f":{index}" if index else "")),
        )
    ):
        fail("INVALID_LINK", 403)
    path = store.path(
        t["tenant_id"], (t["result_keys"] or [t["result_object_key"]])[index]
    )
    if not path.is_file():
        fail("FILE_GONE", 410)
    return FileResponse(
        path,
        media_type=mimetypes.guess_type(path.name)[0],
        filename=tid + (f"-{index}" if index else "") + path.suffix,
        content_disposition_type="attachment" if download else "inline",
    )


class Review(Strict):
    action: Literal["retry_download", "resume_poll", "attach", "close"]
    upstream_id: str = ""


@app.post("/admin/tasks/{tid}/review")
def review(tid: str, p: Review, a: Admin, r: Request):
    with db() as c:
        t = one(
            c,
            "select * from generation_tasks where id=%s and tenant_id=%s for update",
            tid,
            a["tenant_id"],
        ) or fail("TASK_NOT_FOUND", 404)
        state = t["status"]
        if state == "DOWNLOAD_FAILED" and p.action == "retry_download":
            change(c, t, "DOWNLOAD_RETRY", "MANUAL_DOWNLOAD", retry_count=0)
        elif state == "REVIEW" and p.action == "resume_poll":
            change(c, t, "RUNNING", "MANUAL_POLL", retry_count=0, polls=0)
        elif state == "SUBMISSION_UNKNOWN" and p.action == "attach":
            change(
                c,
                t,
                "RUNNING",
                "MANUAL_MATCH",
                provider_task_id=identifier(p.upstream_id),
            )
        elif state == "SUBMISSION_UNKNOWN" and p.action == "close":
            change(c, t, "FAILED", "MANUALLY_CLOSED")
        else:
            fail("INVALID_TRANSITION", 409)
        audit(c, a, "review." + p.action, tid, r.state.rid)
    return {"ok": True}


@app.get("/v1/usage", response_model=responses.Usage, tags=["Client"])
def usage(a: Actor, days: int = Query(7, ge=1, le=365)):
    with db() as c:
        tid = a["tenant_id"]
        scope = (a["role"] != "key", a.get("models", []))
        totals = one(
            c,
            """select count(*) total,count(*) filter(where status='SUCCEEDED') succeeded,count(*) filter(where status='FAILED') failed,
        count(*) filter(where status='QUEUED') queued,count(*) filter(where status in ('PREPARING','SUBMITTING','RUNNING','DOWNLOADING','DOWNLOAD_RETRY')) active,
        count(*) filter(where status in ('SUBMISSION_UNKNOWN','REVIEW','DOWNLOAD_FAILED')) attention,round(avg(elapsed)::numeric,2) seconds
        from generation_tasks t join usage_records u on t.id=u.task_id where t.tenant_id=%s and (%s or t.model_id=any(%s)) and t.created_at>now()-%s*interval '1 day'""",
            tid,
            *scope,
            days,
        )
        series = c.execute(
            """select d::date as day,count(t.id) tasks,count(*) filter(where status='SUCCEEDED') succeeded,count(*) filter(where status='FAILED') failed
         from generate_series(current_date-(%s-1),current_date,interval '1 day') d left join generation_tasks t on t.tenant_id=%s and (%s or t.model_id=any(%s)) and t.created_at>=d and t.created_at<d+interval '1 day' group by d order by d""",
            (days, tid, *scope),
        ).fetchall()
        by_key = c.execute(
            """select coalesce(k.name,'Console') as name,k.prefix,k.requests,count(*) tasks,count(*) filter(where t.status='SUCCEEDED') succeeded,
        count(*) filter(where t.status='FAILED') failed,round(avg(u.elapsed)::numeric,2) seconds,sum(u.estimate) estimate,sum(u.actual) actual,
        t.request_payload->>'resolution' resolution
        from usage_records u join generation_tasks t on u.task_id=t.id left join api_keys k on k.id=u.api_key_id
        where u.tenant_id=%s and (%s or t.model_id=any(%s)) and (%s or k.id=%s) and u.created_at>now()-%s*interval '1 day' group by k.id,resolution""",
            (tid, *scope, scope[0], a["id"], days),
        ).fetchall()
        requests = one(
            c,
            "select coalesce(sum(requests),0) n from api_keys where tenant_id=%s and (%s or id=%s)",
            tid,
            scope[0],
            a["id"],
        )["n"]
    return dict(
        **totals, series=series, by_key=by_key, requests=int(requests), mode=mode
    )


@app.get("/admin/logs")
def logs(a: Admin, q: str = Query("", max_length=100)):
    with db() as c:
        return c.execute(
            """select action,target,request_id,created_at from audit_logs where tenant_id=%s and
    (strpos(action,%s)>0 or strpos(target,%s)>0 or strpos(request_id,%s)>0) order by id desc limit 100""",
            (a["tenant_id"], q, q, q),
        ).fetchall()


class Settings(Strict):
    retention: int = Field(ge=1, le=30)
    rpm: int = Field(ge=30, le=1200)
    active_limit: int = Field(ge=1, le=8)


@app.patch("/admin/settings")
def settings(p: Settings, a: Admin, r: Request):
    if not mock and p.active_limit != 1:
        fail("LIVE_LIMIT")
    with db() as c:
        c.execute(
            "update tenants set rpm=%s,retention=%s,active_limit=%s where id=%s",
            (p.rpm, p.retention, p.active_limit, a["tenant_id"]),
        )
        audit(c, a, "settings.update", rid=r.state.rid)
    return {"ok": True}


@app.get("/admin/provider")
def status(a: Admin):
    try:
        ok = cache.get("provider-health")
        if not ok:
            with connections.client_for(a["tenant_id"]) as client:
                ok = "ready" if client.health_check() else "unavailable"
            cache.setex("provider-health", 60, ok)
    except Exception as e:
        ok = getattr(e, "code", "unavailable")
    return dict(
        mode=mode,
        status=ok,
        version="Fixture 1" if mock else "CLI 1.0.3",
        capabilities=provider.capabilities,
        free_gib=round(shutil.disk_usage(data).free / 2**30, 1),
        active_limit=number("ACTIVE_LIMIT", 8),
        submit_rps=number("SUBMIT_RPS", 3),
        poll_rps=number("POLL_RPS", 12),
        dependencies=json.loads(ready().body),
    )


@app.get("/metrics", include_in_schema=False)
def metrics(a: Admin):
    with db() as c:
        audit(c, a, "metrics.read")
        lines = [
            f'gateway_tasks{{state="{x["status"]}"}} {x["n"]}'
            for x in c.execute(
                "select status,count(*) n from generation_tasks group by status"
            )
        ]
        stats = one(
            c,
            """select avg(extract(epoch from submitted_at-created_at)) queue_seconds,avg(extract(epoch from completed_at-submitted_at)) generation_seconds,
        avg(extract(epoch from completed_at-created_at)) end_to_end_seconds,sum(polls) polls_total,count(*) filter(where status='SUCCEEDED')::float/nullif(count(completed_at),0) success_ratio from generation_tasks""",
        )
        lines.extend(f"gateway_{k} {v}" for k, v in stats.items() if v is not None)
        events = one(
            c,
            """select avg(extract(epoch from g.submitted_at-e.created_at)) as submit_seconds from task_events e join generation_tasks g on e.task_id=g.id where e.status='SUBMITTING'""",
        )
        if events["submit_seconds"] is not None:
            lines.append(f"gateway_submit_seconds {events['submit_seconds']}")
        failures = one(
            c,
            "select count(*) as n from task_events where status in ('DOWNLOAD_FAILED','DOWNLOAD_RETRY')",
        )
        lines.append(f"gateway_download_failures_total {failures['n']}")
        lines.append(f"gateway_provider_ready {int(status(a)['status'] == 'ready')}")
        lines.append(
            f"gateway_cli_processes {len(list(cache.scan_iter('lumina:cli:*')))}"
        )
    return Response(
        generate_latest() + ("\n".join(lines) + "\n").encode(), media_type="text/plain"
    )


def platform(a):
    if a["role"] != "admin" or a["tenant_id"] != "local":
        fail("PLATFORM_ADMIN_REQUIRED", 403)


class GateUpdate(Strict):
    enabled: bool
    epoch: int


@app.get("/admin/control")
def controls(a: Admin):
    platform(a)
    with db() as c:
        g = policy.gate(c)
        users = c.execute(
            "select id,username,tenant_id from users order by username"
        ).fetchall()
        for item in users:
            u = policy.principal(c, item["id"], item["tenant_id"])
            item.update(u, usage=policy.usage(c, u["id"]))
            item["models"] = c.execute(
                "select id,name,enabled from visible_models where tenant_id=%s order by name",
                (u["tenant_id"],),
            ).fetchall()
            item["keys"] = c.execute(
                """select id,name,enabled,revoked,expires_at,models,rpm,policy_version,requests
                from api_keys where tenant_id=%s and owner_id=%s order by created_at desc""",
                (u["tenant_id"], u["id"]),
            ).fetchall()
            item["tenant_limit"] = one(
                c, "select active_limit from tenants where id=%s", u["tenant_id"]
            )["active_limit"]
        return dict(gate=g, users=users, capacity=policy.capacity(), mode=mode)


@app.patch("/admin/control/gate")
def update_gate(p: GateUpdate, a: Admin, r: Request):
    platform(a)
    with db() as c:
        g = policy.gate(c, True)
        if g["epoch"] != p.epoch:
            fail("STALE_POLICY", 409)
        if g["enabled"] == p.enabled:
            return g
        new = one(
            c,
            "update write_gate set enabled=%s,epoch=epoch+1,changed_at=clock_timestamp() returning enabled,epoch,changed_at",
            p.enabled,
        )
        stopped = 0
        if not p.enabled:
            for t in c.execute(
                """select * from generation_tasks where status in ('QUEUED','PREPARING') and provider_task_id is null
            and provider_id=%s for update""",
                (mode,),
            ).fetchall():
                change(c, t, "FAILED", "LIVE_READ_ONLY")
                stopped += 1
        audit(
            c,
            a,
            "gate.enable" if p.enabled else "gate.disable",
            f"epoch={new['epoch']} stopped={stopped}",
            r.state.rid,
        )
        return new


class UserControl(Strict):
    enabled: bool
    generate: bool
    api: bool
    playground: bool
    allowed_models: list[str] | None = Field(max_length=512)
    daily: int | None = Field(ge=0, le=10**9)
    monthly: int | None = Field(ge=0, le=10**9)
    concurrency: int = Field(ge=1, le=8)
    policy_version: int


def check_scope(c, tenant, ids):
    if ids is not None and set(ids) - {
        m["id"]
        for m in c.execute(
            "select id from visible_models where tenant_id=%s", (tenant,)
        ).fetchall()
    }:
        fail("UNSUPPORTED_MODEL")


@app.patch("/admin/control/users/{user}")
def user_control(user: str, p: UserControl, a: Admin, r: Request):
    platform(a)
    with db() as c:
        policy.gate(c, True)
        row = one(c, "select * from users where id=%s", user)
        if not row:
            fail("USER_NOT_FOUND", 404)
        if row["role"] == "admin" and not p.enabled:
            fail("ADMIN_LOCKOUT", 403)
        if row["policy_version"] != p.policy_version:
            fail("STALE_POLICY", 409)
        if p.enabled and p.allowed_models != row["allowed_models"]:
            check_scope(c, row["tenant_id"], p.allowed_models)
        c.execute(
            """update users set enabled=%s,generate=%s,api=%s,playground=%s,allowed_models=%s,
           daily=%s,monthly=%s,concurrency=%s,policy_version=policy_version+1 where id=%s""",
            (
                p.enabled,
                p.generate,
                p.api,
                p.playground,
                p.allowed_models,
                p.daily,
                p.monthly,
                p.concurrency,
                user,
            ),
        )
        audit(
            c,
            a,
            "policy.user",
            canonical(dict(user=user, **p.model_dump())),
            r.state.rid,
        )
    return {"ok": True}


class KeyControl(Strict):
    enabled: bool
    models: list[str] = Field(min_length=1, max_length=512)
    rpm: int = Field(ge=1, le=1200)
    days: int | None = Field(default=None, ge=1, le=365)
    policy_version: int


@app.patch("/admin/control/users/{user}/keys/{kid}")
def key_control(user: str, kid: str, p: KeyControl, a: Admin, r: Request):
    platform(a)
    with db() as c:
        policy.gate(c, True)
        row = one(
            c,
            """select k.tenant_id,k.policy_version,u.allowed_models from api_keys k join users u on u.id=k.owner_id and u.tenant_id=k.tenant_id
         where k.id=%s and k.owner_id=%s and not k.revoked""",
            kid,
            user,
        )
        if not row:
            fail("KEY_NOT_FOUND", 404)
        if row["policy_version"] != p.policy_version:
            fail("STALE_POLICY", 409)
        if p.enabled:
            check_scope(c, row["tenant_id"], p.models)
            if row["allowed_models"] is not None and set(p.models) - set(
                row["allowed_models"]
            ):
                fail("UNSUPPORTED_MODEL")
        c.execute(
            """update api_keys set enabled=%s,models=%s,rpm=%s,expires_at=coalesce(now()+%s::int*interval '1 day',expires_at),
          policy_version=policy_version+1 where id=%s and owner_id=%s""",
            (p.enabled, p.models, p.rpm, p.days, kid, user),
        )
        audit(
            c,
            a,
            "policy.key",
            canonical(dict(user=user, kid=kid, **p.model_dump())),
            r.state.rid,
        )
    return {"ok": True}
