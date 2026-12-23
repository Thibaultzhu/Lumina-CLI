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


def ask(label, default="", valid=bool):
    while True:
        value = (
            input(label + (f" [{default}]" if default else "") + " > ").strip()
            or default
        )
        try:
            if valid(value):
                return value
        except ValueError:
            pass
        print("输入无效，请按提示重试。")


def run(*args, env=None, timeout=30):
    return subprocess.run(
        args, check=False, capture_output=True, text=True, env=env, timeout=timeout
    )


def docker(*args):
    r = run("docker", *args)
    if r.returncode:
        raise SystemExit(
            "无法访问 Docker，请启动本机 Docker 并检查权限和 Compose 版本。"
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
                print(host, "本机 DNS 尚不能解析，请在切换已有代理前完成配置。")
                break
            print(
                host,
                "DNS 未就绪。A 记录应只指向",
                plan["ip"],
                "。检查 AAAA、多地址、CDN 和 DNS 缓存。",
            )
            if ask("修复后输入 r 重查，q 退出", "q", lambda x: x in ("q", "r")) == "q":
                raise SystemExit("未启动新服务。DNS 生效后重新运行 make install。")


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
                "访问端口（1024 至 65535）",
                str(default),
                lambda s: s.isdecimal() and 1024 <= int(s) <= 65535,
            )
        )
        if n not in used and available(ip, n):
            return n
        print("端口已占用或地址不可绑定，请换一个端口或检查网卡。")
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
            "1 模拟体验 Mock，2 真实 Lumina（新库关闭写入）",
            "1",
            lambda x: x in ("1", "2"),
        )
    ]
    reg = (
        ask(
            "1 私有（关闭注册），2 SaaS（开放自助注册）", "1", lambda x: x in ("1", "2")
        )
        == "2"
    )
    kind = ask(
        "1 本机，2 内网 HTTP，3 公网自动 HTTPS，4 已有 HTTPS 代理，5 本机 HTTPS 演练",
        "1",
        lambda x: x in list("12345"),
    )
    p = {"kind": kind, "mode": mode, "reg": reg, "hosts": [], "bind": LOCAL}
    if kind in ("2", "3"):
        ips = addresses()
        print("本机候选网卡", [(ip, category(ip)) for ip in ips] or "未检测到，请手填")
        if kind == "2":
            if mode != "mock":
                raise SystemExit("明文内网仅供 Mock 演练。真实账号请选择 HTTPS。")
            p["bind"] = ask(
                "选择本机内网 IPv4，禁止端口转发到公网",
                next((i for i in ips if category(i) == "内网"), ""),
                lambda i: category(i) == "内网" and available(i, 0),
            )
        else:
            guess = next((i for i in ips if category(i) == "公网"), "")
            if ask("是否向 api.ipify.org 查询出口 IP？输入 y 同意", "n") == "y":
                try:
                    with urllib.request.urlopen(
                        "https://api.ipify.org", timeout=5
                    ) as res:
                        out = res.read(64).decode().strip()
                        if category(out) == "公网":
                            guess = out
                            print(
                                "出口地址",
                                out,
                                "可能有 NAT，出口未必可入站。"
                                if out not in ips
                                else "与网卡一致。",
                            )
                except (ValueError, OSError):
                    print("出口查询失败，请手填。")
            p["ip"] = ask(
                "确认公网入口 IPv4，NAT 需自行转发 TCP 80 和 443",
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
        name = ask("前端域名（小写，不含协议）", valid=domain)
        web = "https://" + name
        api = "https://" + ask("API 域名，同域直接回车", name, domain)
    else:

        def external(s):
            return s.startswith("https://") and domain(
                urlsplit(normalize(s)).hostname, False
            )

        web = normalize(
            ask(
                "现有前端完整地址，如 https://app.example.org",
                valid=lambda s: external(s) and not urlsplit(normalize(s)).path,
            )
        )
        api = normalize(
            ask(
                "完整 API 地址，可含路径前缀，不含 /v1",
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
            raise SystemExit("已有目录，未覆盖。")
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
            "已有实例不属于向导，或配置/权限已变化。请核对备份或换新名称，未覆盖任何文件。"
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
        "1 复用已有镜像，2 重新构建（升级前先备份）", "1", lambda x: x in ("1", "2")
    ) == "1":
        action = "resume"
    print("正在启动，首次构建可能需要几分钟。", flush=True)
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
                "端口冲突。请释放本实例所需端口，或换新实例名选择其他端口。不会停止其他服务。"
            )
        raise SystemExit(
            "启动失败。检查 Docker 镜像源、磁盘、端口和容器健康。镜像缺失请选重新构建。修复后同名重试。"
        )
    print("容器健康检查通过，API 和 Worker 已就绪。")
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
            raise SystemExit("内部证书未就绪，请同名重试。")
        if not root.exists():
            with root.open("x") as f:
                f.write(cert.stdout)
        if root.read_text() != cert.stdout:
            raise SystemExit("内部证书已变化，请检查数据卷，未覆盖旧证书。")
        print(
            "演练仅映射回环，普通浏览器不能直接解析或信任 .test。未修改 hosts 或系统信任。"
        )
        if p["mode"] == "mock":
            print(
                "如需浏览器演练，请按 docs/DEPLOYMENT.md 第 5 种入口准备 Chrome 与 Node，执行"
            )
            print(
                f"node frontend/acceptance.mjs {folder.name[len('lumina-') :]} --open"
            )
        print("终端验证命令")
        print(
            f'curl -q --noproxy "*" --cacert {root} --resolve api.lumina.test:{p["port"]}:127.0.0.1 {p["api"]}/ready'
        )
    if p["kind"] == "4":
        print(
            "请由代理管理员审核并应用", folder / "nginx.locations", "再同名重试检查。"
        )
    for _ in range(15 if p["kind"] == "3" else 3):
        if probe(p, folder):
            print("入口、就绪探针及 OpenAPI 地址验证通过。")
            print("控制台", p["web"], "API", p["api"], "Swagger", p["api"] + "/swagger")
            print(
                "首次登录账号 admin，初始密码请私下读取",
                folder / "admin",
                "。请勿分享。",
            )
            return
        time.sleep(2)
    raise SystemExit(
        "容器已启动，外部入口未通过验证。检查 DNS、证书信任、80/443 转发及代理路径。自动 HTTPS 会继续重试。修复后运行 make install 并选同名实例。"
    )


def main():
    os.chdir(ROOT)
    os.umask(0o077)
    print("Lumina 安装向导。回车采用括号内选项，Ctrl+C 退出。")
    endpoint = os.getenv("DOCKER_HOST") if not os.getenv("DOCKER_CONTEXT") else None
    if not (
        endpoint
        or docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    ).startswith("unix://"):
        raise SystemExit("请在 Docker 主机上使用本地 Docker 套接字运行。")
    docker("info", "--format", "{{.ServerVersion}}")
    version = docker("compose", "version", "--short").lstrip("v")
    if tuple(map(int, version.split(".")[:2])) < (2, 20):
        raise SystemExit("需要 Docker Compose 2.20 或更新版本。")
    run("curl", "--version")
    project = "lumina-" + ask(
        "实例名后缀（小写字母、数字、短横线）",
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
                    "Docker 中已有同名资源，未接管。请更换实例名或找回原配置。"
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
                    "原有数据卷缺失，请确认 Docker 上下文并核对备份。未创建空卷。"
                )
        print("复用现有数据和配置。写入权限沿用原数据库状态。")
    print(
        project, p["mode"], "开放注册" if p["reg"] else "关闭注册", p["web"], p["api"]
    )
    check_dns(p)
    if (
        fresh
        and p["kind"] == "3"
        and not all(available("0.0.0.0", n) for n in (80, 443))
    ):
        raise SystemExit(
            "80 或 443 被占用或无权限。请选择已有代理模式，或协调释放后重试。"
        )
    confirm = {"3": "PUBLIC", "2": "LAN"}.get(p["kind"], "y")
    if confirm == "PUBLIC":
        print(
            "即将在所有 IPv4 接口发布 TCP 80/443 并申请或续期正式证书。确认已获授权且防火墙已配置。"
        )
    if confirm == "LAN":
        print("仅限可信隔离网，明文 HTTP。")
    if ask("输入 " + confirm + " 确认启动，回车取消", "n") != confirm:
        raise SystemExit("取消启动。")
    if fresh:
        save(folder, p)
    launch(folder, p)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("已中断。若已保存，可用同一实例名重试。")
    except (OSError, subprocess.TimeoutExpired):
        sys.exit("请检查 Docker、curl、文件权限及网络后重试，已保存的实例配置会保留。")
