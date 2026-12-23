import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from contextlib import contextmanager
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from psycopg.rows import dict_row
from redis import Redis
from sqlalchemy import URL, create_engine

root = Path(__file__).resolve().parents[2]
local = root / ".local"
load_dotenv(root / ".env")
env = os.environ
mode = env["MODE"]
assert mode in ("mock", "lumina") and len(env["SECRET"]) >= 48
mock = mode == "mock"
home = Path(env.get("CLI_HOME", local / "cli"))
data = local / "data" / mode
data.mkdir(parents=True, exist_ok=True, mode=0o700)
secret = env["SECRET"].encode()
cipher = Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret + b"private").digest()))
web = f"http://127.0.0.1:{env['WEB_PORT']}"
base = f"http://127.0.0.1:{env['API_PORT']}"
url = URL.create(
    "postgresql+psycopg",
    username="lumina",
    password=env["PG_PASSWORD"],
    host=env.get("DB_HOST", "127.0.0.1"),
    port=int(env["PG_PORT"]),
    database=env.get("PG_DATABASE", "lumina"),
)
engine = create_engine(
    url,
    pool_pre_ping=True,
    hide_parameters=True,
    connect_args={"connect_timeout": 3},
    pool_size=8,
    max_overflow=12,
)
cache = Redis(
    host=env.get("CACHE_HOST", "127.0.0.1"),
    port=int(env["REDIS_PORT"]),
    password=env["REDIS_PASSWORD"],
    decode_responses=True,
    socket_timeout=3,
    socket_connect_timeout=2,
    db=0 if mock else 1,
)


@contextmanager
def db():
    with engine.begin() as conn:
        with conn.connection.driver_connection.cursor(row_factory=dict_row) as cursor:
            yield cursor


def one(c, q, *args):
    return c.execute(q, args).fetchone()


def uid(prefix=""):
    return prefix + secrets.token_hex(12)


def sign(value):
    return hmac.digest(secret, value.encode(), "sha256").hex()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def log(**fields):
    print(json.dumps(dict(at=time.time(), provider=mode, **fields)), flush=True)


def number(k, default):
    return int(env.get(k, default))


def limit(name, n, seconds=1):
    return (
        cache.eval(
            """local v=redis.call('incr',KEYS[1])
    if v==1 then redis.call('expire',KEYS[1],ARGV[1]) end
    return v""",
            1,
            "limit:" + name,
            seconds,
        )
        <= n
    )


def audit(c, actor, action, target="", rid=""):
    c.execute(
        "insert into audit_logs(tenant_id,actor,action,target,request_id) values(%s,%s,%s,%s,%s)",
        (actor["tenant_id"], actor["id"], action, target, rid),
    )
