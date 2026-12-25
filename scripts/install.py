"""Interactive installer. No pip packages, no changes to system DNS or trust."""

import hashlib
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.public_url import normalize

LOCAL = "127.0.0.1"
STACKS = Path(".local/stacks")
NETWORKS = [
    ipaddress.ip_network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
]


def system_language():
    for key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.getenv(key)
        if value:
            return "zh" if re.split(r"[-_.@]", value.lower())[0] == "zh" else "en"
    if sys.platform == "darwin":
        try:
            languages = run("defaults", "read", "-g", "AppleLanguages", timeout=3)
            first = re.search(r"[a-zA-Z]+", languages.stdout)
            if first and first.group().lower() == "zh":
                return "zh"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "en"


language = "auto"


def tr(en, zh):
    current = system_language() if language == "auto" else language
    return zh if current == "zh" else en


def ask(label, default="", valid=bool):
    global language
    while True:
        prompt = tr(*label) if isinstance(label, tuple) else label
        value = (
            input(prompt + (f" [{default}]" if default else "") + " > ").strip()
            or default
        )
        if value in ("/en", "/zh", "/auto"):
            language = value[1:]
            continue
        try:
            if valid(value):
                return value
        except ValueError:
            pass
        print(tr("Invalid input. Try again.", "输入无效，请按提示重试。"))


def run(*args, env=None, timeout=30):
    return subprocess.run(
        args, check=False, capture_output=True, text=True, env=env, timeout=timeout
    )


def docker(*args):
    r = run("docker", *args)
    if r.returncode:
        raise SystemExit(
            tr(
                "Docker is unavailable. Start local Docker and check permissions and the Compose version.",
                "无法访问 Docker，请启动本机 Docker 并检查权限和 Compose 版本。",
            )
        )
    return r.stdout.strip()


def category(value):
    ip = ipaddress.IPv4Address(value)
    if any(ip in n for n in NETWORKS):
        return "内网"
    if ip in ipaddress.ip_network("100.64.0.0/10"):
        return "运营商 NAT"
    return "公网" if ip.is_global and not ip.is_multicast else "其他"


def addresses():
    found = set()
    for cmd in (("ip", "-4", "addr"), ("/sbin/ifconfig",)):
        try:
            found.update(re.findall(r"\binet\s+([0-9.]+)", run(*cmd).stdout))
        except OSError:
            pass
    try:
        found.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(a for a in found if category(a) != "其他")


def domain(name, public=True):
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,63}", name):
        return False
    return (
        not public
        or not name.endswith((".test", ".invalid", ".example", ".local", ".localhost"))
    ) and normalize("https://" + name) == "https://" + name


def dns(name, expected=None):
    try:
        records = {
            row[4][0] for row in socket.getaddrinfo(name, 443, type=socket.SOCK_STREAM)
        }
    except OSError:
        return False
    return bool(records) and (not expected or records == {expected})


def check_dns(plan):
    for host in plan["hosts"]:
        while not dns(host, plan.get("ip")):
            if plan["kind"] == "4":
                print(
                    host,
                    tr(
                        "Local DNS is unresolved. Configure it before switching the existing proxy.",
                        "本机 DNS 尚不能解析，请在切换已有代理前完成配置。",
                    ),
                )
                break
            print(
                host,
                tr(
                    "DNS is not ready. A records must point only to",
                    "DNS 未就绪。A 记录应只指向",
                ),
                plan["ip"],
                tr(
                    "Check AAAA records, multiple addresses, CDN and DNS caches.",
                    "。检查 AAAA、多地址、CDN 和 DNS 缓存。",
                ),
            )
            if (
                ask(
                    (
                        "Enter r to recheck after fixing DNS, or q to quit",
                        "修复后输入 r 重查，q 退出",
                    ),
                    "q",
                    lambda x: x in ("q", "r"),
                )
                == "q"
            ):
                raise SystemExit(
                    tr(
                        "No new service started. Run make install again once DNS resolves.",
                        "未启动新服务。DNS 生效后重新运行 make install。",
                    )
                )


def available(ip, port):
    with socket.socket() as sock:
        try:
            sock.bind((ip, port))
            return True
        except OSError:
            return False


def port(ip, default, used):
    while True:
        n = int(
            ask(
                ("Access port (1024 to 65535)", "访问端口（1024 至 65535）"),
                str(default),
                lambda s: s.isdecimal() and 1024 <= int(s) <= 65535,
            )
        )
        if n not in used and available(ip, n):
            return n
        print(
            tr(
                "Port busy or address unavailable. Choose another port or check the interface.",
                "端口已占用或地址不可绑定，请换一个端口或检查网卡。",
            )
        )
        default += 1
        if default > 65535:
            default = 8443


def free(used):
    while True:
        with socket.socket() as sock:
            sock.bind((LOCAL, 0))
            n = sock.getsockname()[1]
            if n not in used:
                return n


def configure():
    mode = {"1": "mock", "2": "lumina"}[
        ask(
            (
                "1 Mock trial, 2 Live Lumina (writes disabled for new databases)",
                "1 模拟体验 Mock，2 真实 Lumina（新库关闭写入）",
            ),
            "1",
            lambda x: x in ("1", "2"),
        )
    ]
    reg = (
        ask(
            (
                "1 Private (registration closed), 2 SaaS (self-registration enabled)",
                "1 私有（关闭注册），2 SaaS（开放自助注册）",
            ),
            "1",
            lambda x: x in ("1", "2"),
        )
        == "2"
    )
    kind = ask(
        (
            "1 Local, 2 LAN HTTP, 3 Public automatic HTTPS, 4 Existing HTTPS proxy, 5 Local HTTPS rehearsal",
            "1 本机，2 内网 HTTP，3 公网自动 HTTPS，4 已有 HTTPS 代理，5 本机 HTTPS 演练",
        ),
        "1",
        lambda x: x in list("12345"),
    )
    p = {"kind": kind, "mode": mode, "reg": reg, "hosts": [], "bind": LOCAL}
    if kind in ("2", "3"):
        ips = addresses()
        print(
            tr("Local interfaces", "本机候选网卡"),
            [
                (
                    ip,
                    tr(
                        {
                            "内网": "Private LAN",
                            "运营商 NAT": "Carrier-grade NAT",
                            "公网": "Public",
                            "其他": "Other",
                        }[category(ip)],
                        category(ip),
                    ),
                )
                for ip in ips
            ]
            or tr("None detected. Enter an address manually.", "未检测到，请手填"),
        )
        if kind == "2":
            if mode != "mock":
                raise SystemExit(
                    tr(
                        "LAN HTTP is for Mock trials only. Use HTTPS for real accounts.",
                        "明文内网仅供 Mock 演练。真实账号请选择 HTTPS。",
                    )
                )
            p["bind"] = ask(
                (
                    "Choose a local private IPv4. Do not forward it to the public internet",
                    "选择本机内网 IPv4，禁止端口转发到公网",
                ),
                next((i for i in ips if category(i) == "内网"), ""),
                lambda i: category(i) == "内网" and available(i, 0),
            )
        else:
            guess = next((i for i in ips if category(i) == "公网"), "")
            if (
                ask(
                    (
                        "Query api.ipify.org for the outbound IP? Enter y to consent",
                        "是否向 api.ipify.org 查询出口 IP？输入 y 同意",
                    ),
                    "n",
                )
                == "y"
            ):
                try:
                    with urllib.request.urlopen(
                        "https://api.ipify.org", timeout=5
                    ) as res:
                        out = res.read(64).decode().strip()
                        if category(out) == "公网":
                            guess = out
                            print(
                                tr("Outbound IP", "出口地址"),
                                out,
                                tr(
                                    "NAT is possible. Inbound access may differ.",
                                    "可能有 NAT，出口未必可入站。",
                                )
                                if out not in ips
                                else tr("Matches a local interface.", "与网卡一致。"),
                            )
                except (ValueError, OSError):
                    print(
                        tr(
                            "IP lookup failed. Enter an address manually.",
                            "出口查询失败，请手填。",
                        )
                    )
            p["ip"] = ask(
                (
                    "Confirm the public IPv4. Forward TCP 80 and 443 if behind NAT",
                    "确认公网入口 IPv4，NAT 需自行转发 TCP 80 和 443",
                ),
                guess,
                lambda i: category(i) == "公网",
            )
            p["bind"] = "0.0.0.0"
    if kind in ("1", "2", "5"):
        p["port"] = port(p["bind"], 8443 if kind == "5" else 8080, [])
    p["web_port"] = p["port"] if kind == "1" else free([p.get("port")])
    p["api_port"] = free([p.get("port"), p["web_port"]])
    if kind in ("1", "2"):
        web = api = f"http://{p['bind']}:{p['port']}"
    elif kind == "5":
        web = f"https://lumina.test:{p['port']}"
        api = f"https://api.lumina.test:{p['port']}"
    elif kind == "3":
        name = ask(
            ("Web domain (lowercase, no protocol)", "前端域名（小写，不含协议）"),
            valid=domain,
        )
        web = "https://" + name
        api = "https://" + ask(
            (
                "API domain (press Enter to use the same domain)",
                "API 域名，同域直接回车",
            ),
            name,
            domain,
        )
    else:

        def external(s):
            return s.startswith("https://") and domain(
                urlsplit(normalize(s)).hostname, False
            )

        web = normalize(
            ask(
                (
                    "Full existing web URL, e.g. https://app.example.org",
                    "现有前端完整地址，如 https://app.example.org",
                ),
                valid=lambda s: external(s) and not urlsplit(normalize(s)).path,
            )
        )
        api = normalize(
            ask(
                (
                    "Full API URL, optional path prefix, without /v1",
                    "完整 API 地址，可含路径前缀，不含 /v1",
                ),
                web,
                lambda s: external(s) and not normalize(s).endswith("/v1"),
            )
        )
    p.update(web=web, api=api)
    if kind in ("3", "4"):
        p["hosts"] = sorted({urlsplit(s).hostname for s in (web, api)})
    return p


def routes(p):
    yield p["web"], "web:8080", p["web_port"]
    if p["api"] != p["web"]:
        yield p["api"], "gateway:8000", p["api_port"]


def render(p, folder):
    env = dict(
        line.split("=", 1) for line in (ROOT / ".env.example").read_text().splitlines()
    )
    for key in ("PG_PASSWORD", "REDIS_PASSWORD", "SECRET"):
        env[key] = secrets.token_hex(32)
    web, api = p["web"], p["api"]
    assert normalize(web) == web and normalize(api) == api
    env.update(
        STACK_MODE=p["mode"],
        MODE=p["mode"],
        WEB_PORT=p["web_port"],
        API_PORT=p["api_port"],
        PUBLIC_WEB_URL=web,
        PUBLIC_API_URL=api,
        UI_API_URL=api if web != api else "",
        API_BASE_ALLOWLIST=api,
        CORS_ORIGINS=web,
        COOKIE_SECURE=str(api.startswith("https")).lower(),
        COOKIE_SAMESITE="none" if len(p["hosts"]) > 1 else "lax",
        ALLOW_REGISTRATION=int(p["reg"]),
        LIVE_WRITES=0,
    )
    files = {".env": "".join(f"{k}={v}\n" for k, v in env.items())}
    k = p["kind"]
    if k == "4":
        lines = []
        for url, _, n in routes(p):
            u = urlsplit(url)
            lines.append(f"""# Inside existing TLS server for {u.netloc}
location {u.path}/ {{
    client_max_body_size 8500000;
    proxy_set_header Host {u.hostname};
    proxy_set_header Forwarded "";
    proxy_set_header X-Forwarded-Host "";
    proxy_set_header X-Forwarded-Proto "";
    proxy_set_header X-Forwarded-For "";
    proxy_read_timeout 180s;
    proxy_pass http://127.0.0.1:{n}/;
    access_log off;
}}
""")
        files["nginx.locations"] = "".join(lines)
    if k in ("2", "3", "5"):
        ports = {"2": [80], "3": [80, 443], "5": [443]}[k]
        edge = {
            "image": "caddy:2-alpine",
            "restart": "unless-stopped",
            "depends_on": {"web": {"condition": "service_healthy"}},
            "ports": [f"{p['bind']}:{p.get('port', n)}:{n}" for n in ports],
            "volumes": [
                f"./{folder}/Caddyfile:/etc/caddy/Caddyfile:ro",
                "edge_data:/data",
                "edge_config:/config",
            ],
        }
        files["edge.yml"] = json.dumps(
            {
                "services": {"edge": edge},
                "volumes": {"edge_data": {}, "edge_config": {}},
            },
            indent=2,
        )
        caddy = (
            "{\n  skip_install_trust\n  auto_https disable_redirects\n}\n"
            if k == "5"
            else ""
        )
        for url, target, _ in routes(p):
            u = urlsplit(url)
            caddy += f"{u.scheme}://{u.hostname} {{\n"
            if k == "5":
                caddy += "  tls internal\n"
            caddy += f"  reverse_proxy {target}\n}}\n"
        files["Caddyfile"] = caddy
    return files


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(folder, p):
    files = render(p, folder)
    manifest = {
        "plan": p,
        "files": {name: digest(data.encode()) for name, data in files.items()},
    }
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        for name, data in {
            **files,
            "install.json": json.dumps(manifest, sort_keys=True),
        }.items():
            path = Path(tmp) / name
            path.write_text(data, encoding="utf8")
            path.chmod(0o600)
        if folder.exists():
            raise SystemExit(
                tr(
                    "Directory already exists. Nothing overwritten.",
                    "已有目录，未覆盖。",
                )
            )
        os.rename(tmp, folder)


def load(folder):
    try:
        if folder.is_symlink() or folder.stat().st_mode & 0o077:
            raise ValueError
        state = json.loads((folder / "install.json").read_text())
        p = state["plan"]
        expected = render(p, folder)
        if set(expected) != set(state["files"]):
            raise ValueError
        for name, content in expected.items():
            if name != ".env" and digest(content.encode()) != state["files"][name]:
                raise ValueError
        settings = dict(
            line.split("=", 1) for line in (folder / ".env").read_text().splitlines()
        )
        if any(
            str(value) != settings[key]
            for key, value in {
                "PUBLIC_WEB_URL": p["web"],
                "PUBLIC_API_URL": p["api"],
                "STACK_MODE": p["mode"],
                "WEB_PORT": p["web_port"],
                "API_PORT": p["api_port"],
                "ALLOW_REGISTRATION": int(p["reg"]),
            }.items()
        ):
            raise ValueError
        for name, value in state["files"].items():
            path = folder / name
            if path.is_symlink() or digest(path.read_bytes()) != value:
                raise ValueError
        if (folder / "edge.yml").exists() != ("edge.yml" in state["files"]) or (
            folder / "admin"
        ).is_symlink():
            raise ValueError
        return state["plan"]
    except (OSError, KeyError, ValueError, AssertionError, TypeError):
        raise SystemExit(
            tr(
                "Unknown instance or changed configuration or permissions. Check backups or use a different name. Nothing overwritten.",
                "已有实例不属于向导，或配置/权限已变化。请核对备份或换新名称，未覆盖任何文件。",
            )
        )


def probe(p, folder):
    opts = ["curl", "-q", "-fsS", "--noproxy", "*", "--max-time", "5"]
    if p["kind"] == "5":
        opts += ["--cacert", str(folder / "root.crt")]
    for url, path in [
        (p["web"], "/runtime.js"),
        (p["api"], "/health"),
        (p["api"], "/ready"),
        (p["api"], "/swagger"),
        (p["api"], "/openapi.json"),
    ]:
        u = urlsplit(url)
        target = []
        if p["kind"] in ("3", "5"):
            target = ["--resolve", f"{u.hostname}:{u.port or 443}:127.0.0.1"]
        r = run(*opts, *target, url + path)
        if r.returncode:
            return False
        if (
            path == "/runtime.js"
            and "window.LUMINA_API="
            + json.dumps(p["api"] if p["api"] != p["web"] else "")
            + ";"
            not in r.stdout
        ):
            return False
        if path == "/swagger" and p["api"] + "/openapi.json" not in r.stdout:
            return False
        if path in ("/health", "/ready"):
            try:
                body = json.loads(r.stdout)
                if path == "/health" and body["mode"] != p["mode"]:
                    return False
                if path == "/ready" and not all(
                    body[k] is True
                    for k in (
                        "postgres",
                        "redis",
                        "dispatch",
                        "submit",
                        "poll",
                        "asset",
                    )
                ):
                    return False
            except (ValueError, KeyError, TypeError):
                return False
        if path == "/openapi.json":
            try:
                if json.loads(r.stdout)["servers"][0]["url"] != p["api"]:
                    return False
            except (KeyError, IndexError, ValueError, TypeError):
                return False
    return True


def launch(folder, p):
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "HOME", "USER", "TMPDIR", "LANG", "SSH_AUTH_SOCK")
        or k.startswith("DOCKER_")
    }
    env.update(
        STACK_MODE=p["mode"], STACK_PROJECT=folder.name, INSTALL_CHECKED=folder.name
    )
    action = "up"
    if (folder / "admin").is_file() and ask(
        (
            "1 Reuse images, 2 Rebuild (back up before upgrading)",
            "1 复用已有镜像，2 重新构建（升级前先备份）",
        ),
        "1",
        lambda x: x in ("1", "2"),
    ) == "1":
        action = "resume"
    print(
        tr(
            "Starting. The first build may take a few minutes.",
            "正在启动，首次构建可能需要几分钟。",
        ),
        flush=True,
    )
    result = run("bash", "scripts/stack.sh", action, env=env, timeout=2400)
    if result.returncode:
        msg = (result.stdout + result.stderr).lower()
        if any(
            s in msg
            for s in (
                "port is already allocated",
                "address already in use",
                "ports are not available",
                "bind:",
            )
        ):
            raise SystemExit(
                tr(
                    "Port conflict. Free the required ports or choose another instance name and port. No other service will be stopped.",
                    "端口冲突。请释放本实例所需端口，或换新实例名选择其他端口。不会停止其他服务。",
                )
            )
        raise SystemExit(
            tr(
                "Startup failed. Check Docker registry access, disk, ports and container health. Rebuild missing images, then retry with the same name.",
                "启动失败。检查 Docker 镜像源、磁盘、端口和容器健康。镜像缺失请选重新构建。修复后同名重试。",
            )
        )
    print(
        tr(
            "Containers healthy. The API and workers are ready.",
            "容器健康检查通过，API 和 Worker 已就绪。",
        )
    )
    if p["kind"] == "5":
        cert = run(
            "docker",
            "compose",
            "-p",
            folder.name,
            "-f",
            "docker-compose.yml",
            "-f",
            str(folder / "edge.yml"),
            "--env-file",
            str(folder / ".env"),
            "--profile",
            p["mode"],
            "exec",
            "-T",
            "edge",
            "cat",
            "/data/caddy/pki/authorities/local/root.crt",
            env=dict(env, GATEWAY_ENV_FILE=str(folder / ".env")),
        )
        root = folder / "root.crt"
        if cert.returncode or not cert.stdout.startswith("-----BEGIN CERTIFICATE-----"):
            raise SystemExit(
                tr(
                    "Internal certificate not ready. Retry with the same name.",
                    "内部证书未就绪，请同名重试。",
                )
            )
        if not root.exists():
            with root.open("x") as f:
                f.write(cert.stdout)
        if root.read_text() != cert.stdout:
            raise SystemExit(
                tr(
                    "Internal certificate changed. Check volumes. The previous certificate was preserved.",
                    "内部证书已变化，请检查数据卷，未覆盖旧证书。",
                )
            )
        print(
            tr(
                "Loopback rehearsal only. Browsers do not normally resolve or trust .test. System trust and hosts were left unchanged.",
                "演练仅映射回环，普通浏览器不能直接解析或信任 .test。未修改 hosts 或系统信任。",
            )
        )
        if p["mode"] == "mock":
            print(
                tr(
                    "For browser rehearsal prepare Chrome and Node as in option 5 of docs/en/DEPLOYMENT.md, then run",
                    "如需浏览器演练，请按 docs/DEPLOYMENT.md 第 5 种入口准备 Chrome 与 Node，执行",
                )
            )
            print(
                f"node frontend/acceptance.mjs {folder.name[len('lumina-') :]} --open"
            )
        print(tr("Terminal verification", "终端验证命令"))
        print(
            f'curl -q --noproxy "*" --cacert {root} --resolve api.lumina.test:{p["port"]}:127.0.0.1 {p["api"]}/ready'
        )
    if p["kind"] == "4":
        print(
            tr(
                "Have the proxy administrator review and apply",
                "请由代理管理员审核并应用",
            ),
            folder / "nginx.locations",
            tr("then retry with the same instance name.", "再同名重试检查。"),
        )
    for _ in range(15 if p["kind"] == "3" else 3):
        if probe(p, folder):
            print(
                tr(
                    "Entry point, readiness and OpenAPI URLs verified.",
                    "入口、就绪探针及 OpenAPI 地址验证通过。",
                )
            )
            print(
                tr("Console", "控制台"),
                p["web"],
                "API",
                p["api"],
                "Swagger",
                p["api"] + "/swagger",
            )
            print(
                tr(
                    "First login username is admin. Read the initial password privately from",
                    "首次登录账号 admin，初始密码请私下读取",
                ),
                folder / "admin",
                tr("Keep it confidential.", "。请勿分享。"),
            )
            return
        time.sleep(2)
    raise SystemExit(
        tr(
            "Containers started but external checks failed. Check DNS, TLS trust, 80/443 forwarding and proxy paths. Automatic HTTPS keeps retrying. After fixing, rerun make install with the same name.",
            "容器已启动，外部入口未通过验证。检查 DNS、证书信任、80/443 转发及代理路径。自动 HTTPS 会继续重试。修复后运行 make install 并选同名实例。",
        )
    )


def main():
    global language
    language = os.environ.get("LUMINA_LANG", "auto").lower()
    if language not in ("auto", "zh", "en"):
        language = "auto"
    print("Language / 语言 · /en English · /zh 简体中文 · /auto System / 跟随系统")
    os.chdir(ROOT)
    os.umask(0o077)
    print(
        tr(
            "Lumina setup wizard. Press Enter for bracketed defaults or Ctrl+C to quit.",
            "Lumina 安装向导。回车采用括号内选项，Ctrl+C 退出。",
        )
    )
    endpoint = os.getenv("DOCKER_HOST") if not os.getenv("DOCKER_CONTEXT") else None
    if not (
        endpoint
        or docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    ).startswith("unix://"):
        raise SystemExit(
            tr(
                "Run on the Docker host using a local Docker socket.",
                "请在 Docker 主机上使用本地 Docker 套接字运行。",
            )
        )
    docker("info", "--format", "{{.ServerVersion}}")
    version = docker("compose", "version", "--short").lstrip("v")
    if tuple(map(int, version.split(".")[:2])) < (2, 20):
        raise SystemExit(
            tr(
                "Docker Compose 2.20 or later is required.",
                "需要 Docker Compose 2.20 或更新版本。",
            )
        )
    run("curl", "--version")
    project = "lumina-" + ask(
        (
            "Instance suffix (lowercase letters, digits and hyphens)",
            "实例名后缀（小写字母、数字、短横线）",
        ),
        "demo",
        lambda s: re.fullmatch("[a-z0-9][a-z0-9-]{0,30}", s),
    )
    STACKS.mkdir(parents=True, exist_ok=True)
    folder = STACKS / project
    fresh = not folder.exists()
    label = "label=com.docker.compose.project=" + project
    if fresh:
        for cmd in [("ps", "-a"), ("volume", "ls"), ("network", "ls")]:
            if docker(*cmd, "-q", "--filter", label):
                raise SystemExit(
                    tr(
                        "Docker resources already exist under this name. Choose another or restore the original configuration. No takeover attempted.",
                        "Docker 中已有同名资源，未接管。请更换实例名或找回原配置。",
                    )
                )
        p = configure()
    else:
        p = load(folder)
        if (folder / "admin").is_file():
            volumes = set(docker("volume", "ls", "-q", "--filter", label).splitlines())
            names = ["pgdata", "cache", "media", "credentials"]
            if (folder / "edge.yml").exists():
                names += ["edge_data", "edge_config"]
            if any(project + "_" + v not in volumes for v in names):
                raise SystemExit(
                    tr(
                        "Existing volumes missing. Check Docker context and backups. No empty volume was created.",
                        "原有数据卷缺失，请确认 Docker 上下文并核对备份。未创建空卷。",
                    )
                )
        print(
            tr(
                "Reusing saved data and configuration. The database retains the existing write policy.",
                "复用现有数据和配置。写入权限沿用原数据库状态。",
            )
        )
    print(
        project,
        p["mode"],
        tr("Registration enabled", "开放注册")
        if p["reg"]
        else tr("Registration disabled", "关闭注册"),
        p["web"],
        p["api"],
    )
    check_dns(p)
    if (
        fresh
        and p["kind"] == "3"
        and not all(available("0.0.0.0", n) for n in (80, 443))
    ):
        raise SystemExit(
            tr(
                "Port 80 or 443 is busy or inaccessible. Choose existing proxy mode or free the ports and retry.",
                "80 或 443 被占用或无权限。请选择已有代理模式，或协调释放后重试。",
            )
        )
    confirm = {"3": "PUBLIC", "2": "LAN"}.get(p["kind"], "y")
    if confirm == "PUBLIC":
        print(
            tr(
                "This publishes TCP 80/443 on all IPv4 interfaces and requests or renews a production certificate. Verify authorization and firewall settings.",
                "即将在所有 IPv4 接口发布 TCP 80/443 并申请或续期正式证书。确认已获授权且防火墙已配置。",
            )
        )
    if confirm == "LAN":
        print(
            tr(
                "Trusted isolated networks only. Traffic uses unencrypted HTTP.",
                "仅限可信隔离网，明文 HTTP。",
            )
        )
    if (
        ask(
            (
                f"Type {confirm} to start, or Enter to cancel",
                f"输入 {confirm} 确认启动，回车取消",
            ),
            "n",
        )
        != confirm
    ):
        raise SystemExit(tr("Startup cancelled.", "取消启动。"))
    if fresh:
        save(folder, p)
    launch(folder, p)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit(
            tr(
                "Interrupted. Retry with the same name if configuration was saved.",
                "已中断。若已保存，可用同一实例名重试。",
            )
        )
    except (OSError, subprocess.TimeoutExpired):
        sys.exit(
            tr(
                "Check Docker, curl, file permissions and networking, then retry. Saved configuration is retained.",
                "请检查 Docker、curl、文件权限及网络后重试，已保存的实例配置会保留。",
            )
        )
