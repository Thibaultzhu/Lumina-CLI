import { createRoot } from "react-dom/client";
import {
  useState,
  useEffect,
  useContext,
  createContext,
  ReactNode,
  FormEvent,
} from "react";
import { BrowserRouter, NavLink, Link, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Clapperboard,
  Boxes,
  ListVideo,
  KeyRound,
  Network,
  ChartNoAxesCombined,
  ScrollText,
  Settings2,
  BookOpen,
  Menu,
  Sun,
  Moon,
  Languages,
  LogOut,
  ArrowRight,
  Plus,
  RefreshCw,
  Copy,
  Check,
  Download,
  Play,
  Activity,
  Timer,
  Layers,
  CheckCircle2,
  Server,
  ChevronRight,
  Video,
  PanelTop,
  ArrowUpRight,
  X,
  LockKeyhole,
  Command,
} from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";
import { api, session, useData, route, Task, Model } from "./api";
import "@fontsource-variable/inter";
import "@fontsource/ibm-plex-mono/400.css";
import "./style.css";
import { SchemaExplorer, codeExample } from "./SchemaExplorer";

import { Deployment, SyncClock } from "./Deployment";
import Control from "./Control";
const links = [
  ["overview", "Overview", "概览", LayoutDashboard],
  ["playground", "Playground", "生成工作台", Clapperboard],
  ["models", "Models", "模型", Boxes],
  ["tasks", "Tasks", "任务", ListVideo],
  ["connection", "Lumina 账号", "Lumina 账号", Network],
  ["keys", "API Keys", "API 密钥", KeyRound],
  ["providers", "Providers", "服务提供方", Network],
  ["usage", "Usage", "用量", ChartNoAxesCombined],
  ["logs", "Logs", "日志", ScrollText],
  ["settings", "Settings", "设置", Settings2],
  ["control", "Write access", "写入与权限", Settings2],
  ["docs", "API Documentation", "API 文档", BookOpen],
] as const;
const labels: Record<string, string> = {
  succeeded: "已成功",
  failed: "失败",
  queued: "排队中",
  running: "运行中",
  submitting: "提交中",
  preparing: "准备中",
  downloading: "下载中",
  submission_unknown: "提交状态未知",
  review: "待核对",
  download_retry: "重试下载",
  download_failed: "下载失败",
  ready: "就绪",
  revoked: "已撤销",
  active: "有效",
};
const ctx = createContext<any>({});
const date = (d: string) =>
  d
    ? new Date(d).toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";
const pretty = (v: string) =>
  v.replaceAll("_", " ").replace(/^./, (s) => s.toUpperCase());
function Logo() {
  return (
    <div className="logo">
      <svg width="34" height="34" viewBox="0 0 40 40" fill="none">
        {[0, 1, 2, 3, 4].map((i) => (
          <ellipse
            key={i}
            cx="20"
            cy="20"
            rx="7"
            ry="17"
            transform={"rotate(" + i * 36 + " 20 20)"}
            stroke="currentColor"
            strokeWidth="2.1"
          />
        ))}
      </svg>
      Lumina
    </div>
  );
}
function Status({ value }: { value: string }) {
  const { zh } = useContext(ctx);
  return (
    <span className={"badge " + value}>
      <i />
      {(zh && labels[value]) || pretty(value)}
    </span>
  );
}
function CopyButton({ value }: { value: string }) {
  const [ok, set] = useState(false);
  return (
    <button
      aria-label="Copy"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        set(true);
        setTimeout(() => set(false), 1500);
      }}
    >
      {ok ? <Check /> : <Copy />}
      {ok ? "Copied" : "Copy"}
    </button>
  );
}
function Code({ value }: { value: string }) {
  return (
    <div className="code">
      <CopyButton value={value} />
      <pre>{value}</pre>
    </div>
  );
}
function Empty({ children }: { children?: ReactNode }) {
  return (
    <div className="empty">
      <Layers />
      {children || "No records yet"}
    </div>
  );
}
function ErrorText({ text }: { text: string }) {
  return text ? <p role="alert">{text}</p> : null;
}
function Login({ reload }: { reload: () => void }) {
  const [error, fail] = useState(""),
    [busy, set] = useState(false);
  const [signup, toggle] = useState(false);
  const health = useData("/health");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    set(true);
    try {
      await api(
        signup ? "/admin/register" : "/admin/login",
        "POST",
        Object.fromEntries(new FormData(e.currentTarget)),
      );
      if (signup) location.assign("/connection");
      else reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      set(false);
    }
  }
  return (
    <main className="login">
      <div className="art">
        <Logo />
        <div className="mesh">
          <svg viewBox="0 0 820 550">
            {Array.from({ length: 46 }, (_, i) => (
              <path
                key={i}
                d={`M-20 ${110 + i * 6} Q155 ${555 + i * 2} 390 ${220 + i * 4} T860 ${100 + i * 8}`}
                fill="none"
                stroke={i % 4 ? "#a89aff" : "#faeaff"}
                opacity={0.94 - i * 0.012}
                strokeWidth="1.5"
              />
            ))}
          </svg>
        </div>
        <div>
          <h1>
            Media infrastructure.
            <br />
            One gateway.
          </h1>
          <p>Manage models, generation tasks and access.</p>
        </div>
      </div>
      <form onSubmit={submit}>
        <Logo />
        <small className="eyebrow">
          API GATEWAY /{" "}
          {health.data?.mode === "mock"
            ? "MOCK"
            : health.data
              ? "LIVE"
              : "LOCAL"}
        </small>
        <h1>{signup ? "创建个人账号" : "Sign in"}</h1>
        <p>
          {signup
            ? "每个账号拥有独立工作区。注册后绑定自己的 Lumina。"
            : health.data?.registration === false
              ? "此部署已关闭自助注册，请使用分配的账号。"
              : "使用平台账号登录，首次使用请创建个人账号。"}
        </p>
        <label>
          Username
          <input
            name="username"
            autoComplete="username"
            key={String(signup)}
            defaultValue={signup ? "" : "admin"}
            pattern={signup ? "[a-zA-Z0-9][a-zA-Z0-9_.\\-]{2,47}" : undefined}
            placeholder={
              signup ? "3–48 位英文字母、数字、点、横线或下划线" : ""
            }
            required
          />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            key={String(signup)}
            minLength={signup ? 12 : 1}
            autoComplete={signup ? "new-password" : "current-password"}
            placeholder={signup ? "至少 12 个字符" : "Enter your password"}
            required
          />
        </label>
        <ErrorText text={error || health.error} />
        <button className="primary" disabled={busy}>
          {busy ? "请稍候…" : signup ? "创建账号并继续" : "Sign in"}{" "}
          <ArrowRight />
        </button>
        {health.data?.registration !== false && (
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              toggle(!signup);
              fail("");
            }}
          >
            {signup ? "返回登录" : "创建个人账号"}
          </button>
        )}{" "}
        <p className="hint">
          <LockKeyhole />
          请勿在这里输入 Lumina API Key。
        </p>
      </form>
    </main>
  );
}
function App() {
  const me = useData("/admin/me", 5000);
  const [zh, lang] = useState(localStorage.lang === "zh"),
    [dark, theme] = useState(localStorage.theme === "dark"),
    [open, menu] = useState(false);
  const path = useLocation().pathname.split("/")[1] || "overview";
  const tr = (en: string, cn: string) => (zh ? cn : en);
  const nav = links.find((n) => n[0] === path) || links[0];
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.theme = dark ? "dark" : "light";
    localStorage.lang = zh ? "zh" : "en";
    document.documentElement.lang = zh ? "zh" : "en";
  }, [zh, dark]);
  if (!me.data || me.error)
    return me.error ? <Login reload={me.reload} /> : <Empty>Connecting…</Empty>;
  session(me.data.csrf);
  const live = me.data.mode === "lumina",
    admin = me.data.role === "admin";
  const pages: Record<string, ReactNode> = {
    overview: <Overview />,
    playground: <Playground />,
    models: <Models />,
    tasks: <Tasks />,
    connection: <Connection />,
    keys: <Keys />,
    providers: <Providers />,
    usage: <Usage />,
    logs: <Logs />,
    settings: <Settings />,
    control: <Control refresh={me.reload} />,
    docs: <Docs />,
  };
  const allowed = (id: string) =>
    id === "control"
      ? admin && me.data.tenant_id === "local"
      : admin ||
        (me.data.owner && ["connection", "keys"].includes(id)) ||
        !["providers", "settings", "keys", "connection", "logs"].includes(id);
  return (
    <ctx.Provider
      value={{ me: me.data, refresh: me.reload, live, admin, tr, zh }}
    >
      <div className="layout">
        {open && (
          <button
            className="shade"
            onClick={() => menu(false)}
            aria-label="Close menu"
          />
        )}
        <aside className={open ? "open" : ""}>
          <Logo />
          <div className="workspace">
            <div className="square">
              <Command />
            </div>
            <div>
              <b>Local workspace</b>
              <small>
                {me.data.settings.name} · {me.data.role}
              </small>
            </div>
          </div>
          <nav>
            {links.map(
              ([id, en, cn, Icon], i) =>
                allowed(id) && (
                  <div key={id}>
                    {(i === 0 || i === 4 || i === 11) && (
                      <small className="eyebrow">
                        {i === 0
                          ? tr("Workspace", "工作区")
                          : i === 4
                            ? tr("Management", "管理")
                            : tr("Resources", "资源")}
                      </small>
                    )}
                    <NavLink
                      to={"/" + id}
                      className={path === id ? "selected" : ""}
                      onClick={() => menu(false)}
                    >
                      <Icon />
                      {tr(en, cn)}
                    </NavLink>
                  </div>
                ),
            )}
          </nav>
          <div className="account">
            <div className="avatar">{me.data.username[0].toUpperCase()}</div>
            <div>
              <b>{me.data.username}</b>
              <small>{admin ? "Administrator" : "Member"}</small>
            </div>
            <button
              aria-label="Sign out"
              title="Sign out"
              onClick={async () => {
                await api("/admin/logout", "POST");
                location.assign("/");
              }}
            >
              <LogOut />
            </button>
          </div>
        </aside>
        <div className="body">
          <header>
            <button
              className="hamb"
              aria-label="Menu"
              onClick={() => menu(!open)}
            >
              <Menu />
            </button>
            <span className="crumb">
              API Gateway <ChevronRight />
            </span>
            {tr(nav[1], nav[2])}
            <div className="push" />
            <span className={"mode " + (live ? "live" : "")}>
              <i />
              {live ? "LIVE" : "MOCK"}
              {me.data.gate && !me.data.gate.enabled ? " · 只读" : ""}
            </span>
            <button aria-label="Language" onClick={() => lang(!zh)}>
              <Languages />
              {zh ? "EN" : "中文"}
            </button>
            <button aria-label="Theme" onClick={() => theme(!dark)}>
              {dark ? <Sun /> : <Moon />}
            </button>
          </header>
          <main className="page" key={path}>
            {allowed(path) ? (
              pages[path] || <Overview />
            ) : (
              <Empty>Administrator access required</Empty>
            )}
          </main>
        </div>
      </div>
    </ctx.Provider>
  );
}
function Title({
  text,
  sub,
  children,
}: {
  text: string;
  sub: string;
  children?: ReactNode;
}) {
  return (
    <div className="title">
      <div>
        <h1>{text}</h1>
        <p>{sub}</p>
      </div>
      {children}
    </div>
  );
}
function Health({ provider: p }: { provider: any }) {
  const { live } = useContext(ctx);
  return (
    <section>
      <h2>
        <Server />
        Provider health
      </h2>
      {!p ? (
        <Empty>Checking…</Empty>
      ) : (
        <>
          <div className="row">
            <b>{live ? "Lumina CLI" : "MockProvider"}</b>
            <Status value={p.status} />
          </div>
          {Object.entries(p.dependencies).map(([k, v]) => (
            <div className="row" key={k}>
              <span>{pretty(k)}</span>
              <span className={v ? "green" : "red"}>
                {v ? "Online" : "Offline"}
              </span>
            </div>
          ))}
        </>
      )}
    </section>
  );
}
function Chart({ data }: { data: any[] }) {
  return (
    <section className="chart">
      <h2>
        <Activity />
        Generation activity
      </h2>
      <div className="legend">
        <i />
        Total tasks <i />
        Succeeded
      </div>
      <ResponsiveContainer width="100%" height={220}>
        <AreaChart data={data} margin={{ top: 12, left: -22, right: 18 }}>
          <defs>
            <linearGradient id="fade" x2="0" y2="1">
              <stop stopColor="#7660f5" stopOpacity={0.24} />
              <stop offset="1" stopColor="#7660f5" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid
            vertical={false}
            strokeDasharray="4 4"
            stroke="var(--line)"
          />
          <XAxis
            dataKey="day"
            tickFormatter={(x) => x.slice(5)}
            axisLine={false}
            tickLine={false}
            minTickGap={8}
          />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} />
          <Tooltip
            contentStyle={{
              background: "var(--card)",
              borderColor: "var(--line)",
              borderRadius: 10,
            }}
          />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="tasks"
            stroke="#7660f5"
            fill="url(#fade)"
            strokeWidth={3}
          />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="succeeded"
            stroke="#0eae8a"
            fill="none"
            strokeDasharray="4 4"
            strokeWidth={2}
          />
        </AreaChart>
      </ResponsiveContainer>
    </section>
  );
}
function Overview() {
  const { tr, admin, live } = useContext(ctx);
  const u = useData("/v1/usage", 12000),
    p = useData(admin ? "/admin/provider" : "", 30000),
    tasks = useData(route + "?limit=5", 8000);
  const d = u.data;
  if (!d) return <Empty>{u.error || "Loading workspace…"}</Empty>;
  const completed = d.succeeded + d.failed;
  return (
    <>
      <Title
        text={tr("Overview", "概览")}
        sub={tr(
          "Gateway performance over the last 7 days.",
          "过去 7 天的网关运行情况。",
        )}
      >
        <Link className="primary" to="/playground">
          <Plus />
          {tr("New generation", "创建任务")}
        </Link>
      </Title>
      <div className="stats">
        {[
          [Activity, "API requests", d.requests, "All time · API keys"],
          [
            Layers,
            "Tasks",
            d.total,
            d.queued + " queued · " + d.active + " active",
          ],
          [
            CheckCircle2,
            "Success rate",
            completed
              ? ((d.succeeded / completed) * 100).toFixed(1) + "%"
              : "—",
            d.succeeded + " succeeded · " + d.failed + " failed",
          ],
          [
            Timer,
            "Avg. duration",
            d.seconds ? d.seconds + "s" : "—",
            "End to end",
          ],
        ].map(([Icon, k, v, sub]) => (
          <section key={k}>
            <div className="metric">
              <Icon />
              {k}
            </div>
            <strong>{v}</strong>
            <small>{sub}</small>
          </section>
        ))}
      </div>
      {d.attention > 0 && (
        <Link className="notice" to="/tasks">
          {d.attention} tasks need review <ArrowRight />
        </Link>
      )}
      <div className={admin ? "split" : ""}>
        <Chart data={d.series} />
        {admin && <Health provider={p.data} />}
      </div>
      <section>
        <h2>
          Recent tasks
          <Link to="/tasks" className="right">
            View all <ArrowRight />
          </Link>
        </h2>
        <TaskList items={tasks.data?.items} />
      </section>
      {!live && (
        <p className="hint">
          Mock mode · All outputs use the local test clip. No Lumina credits are
          used.
        </p>
      )}
    </>
  );
}
function TaskList({ items }: { items?: Task[] }) {
  if (!items?.length)
    return <Empty>{items ? "No matching tasks" : "Loading…"}</Empty>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {["Task ID", "Model", "Mode", "Status", "Created", ""].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((t) => (
            <tr key={t.id}>
              <td>
                <Link className="mono" to={"/tasks/" + t.id}>
                  {t.id.slice(0, 12)}…
                </Link>
              </td>
              <td>{t.model}</td>
              <td>{pretty(t.request_payload.mode)}</td>
              <td>
                <Status value={t.status} />
              </td>
              <td>{date(t.created_at)}</td>
              <td>
                <Link to={"/tasks/" + t.id} aria-label="Details">
                  <ChevronRight />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
const done = [
  "succeeded",
  "failed",
  "submission_unknown",
  "review",
  "download_failed",
];
function Detail({ id }: { id: string }) {
  const { admin } = useContext(ctx);
  const [poll, set] = useState(1300),
    [error, fail] = useState("");
  const { data: t, reload, error: loadError } = useData(route + "/" + id, poll);
  useEffect(() => {
    if (t && done.includes(t.status)) set(0);
  }, [t]);
  if (!t || loadError) return <Empty>{loadError || "Loading task…"}</Empty>;
  async function review(action: string) {
    const upstream_id =
      action === "attach" ? prompt("Verified provider task ID") : "";
    if (
      upstream_id === null ||
      !confirm("Apply this review decision? No generation will be submitted.")
    )
      return;
    try {
      await api("/admin/tasks/" + id + "/review", "POST", {
        action,
        upstream_id,
      });
      set(1300);
      reload();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <section className="detail">
      <h2>
        <Video />
        Output <span className="push" />
        <Status value={t.status} />
      </h2>
      {t.output ? (
        <>
          {t.output.urls.map((url: string, i: number) => (
            <div key={i}>
              {t.media === "audio" ? (
                <audio controls src={url} />
              ) : t.media === "image" ? (
                <img src={url} alt={"Output " + (i + 1)} />
              ) : (
                <video controls playsInline preload="metadata" src={url} />
              )}
              {i > 0 && (
                <a href={url + "&download=true"} download>
                  Download {i + 1}
                </a>
              )}
            </div>
          ))}
          <div className="row">
            <a href={t.output.url + "&download=true"} download>
              <Download />
              Download {t.media}
            </a>
            <button onClick={reload}>
              <RefreshCw />
              Renew link
            </button>
          </div>
        </>
      ) : (
        <Empty>
          {t.error?.message ||
            (t.status === "succeeded" ? "File expired" : "Waiting for output…")}
        </Empty>
      )}
      <ErrorText text={error || t.error?.code} />
      <div className="actions">
        {admin && t.status === "submission_unknown" && (
          <>
            <button onClick={() => review("attach")}>Attach verified ID</button>
            <button onClick={() => review("close")}>Close after review</button>
          </>
        )}
        {admin && t.status === "review" && (
          <button onClick={() => review("resume_poll")}>Resume polling</button>
        )}
        {admin && t.status === "download_failed" && (
          <button onClick={() => review("retry_download")}>
            Retry download
          </button>
        )}
      </div>
      <Link className="mono" to={"/tasks/" + id}>
        {id}
      </Link>
      <small className="mono">{t.request_id}</small>
      <p>
        {[
          t.model,
          t.media,
          t.request_payload.mode,
          t.request_payload.resolution,
          t.request_payload.aspect_ratio,
        ]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <h3>Timeline</h3>
      {t.events
        .filter(
          (v: any, i: number) =>
            v.status !== t.events[i - 1]?.status || v.reason,
        )
        .map((ev: any, i: number) => (
          <div className="event" key={i}>
            <Status value={ev.status.toLowerCase()} />
            <small>
              {ev.reason} {new Date(ev.created_at).toLocaleTimeString()}
            </small>
          </div>
        ))}
    </section>
  );
}
function Tasks() {
  const id = useLocation().pathname.split("/")[2];
  const { tr } = useContext(ctx);
  const [page, set] = useState(1),
    [q, search] = useState(""),
    [s, filter] = useState("");
  const t = useData(
    id
      ? ""
      : route +
          "?page=" +
          page +
          "&limit=12&q=" +
          encodeURIComponent(q) +
          "&status=" +
          s,
    6500,
  );
  if (id)
    return (
      <>
        <Link to="/tasks">← All tasks</Link>
        <Detail key={id} id={id} />
      </>
    );
  return (
    <>
      <Title
        text={tr("Tasks", "任务")}
        sub="Inspect state transitions and delivered files."
      />
      <section>
        <div className="actions">
          <input
            placeholder="Search task, model or request ID"
            value={q}
            onChange={(e) => {
              search(e.target.value);
              set(1);
            }}
          />
          <select
            aria-label="Status"
            value={s}
            onChange={(e) => {
              filter(e.target.value);
              set(1);
            }}
          >
            <option value="">All states</option>
            {[
              "queued",
              "preparing",
              "submitting",
              "running",
              "downloading",
              "download_retry",
              ...done,
            ].map((v) => (
              <option value={v} key={v}>
                {pretty(v)}
              </option>
            ))}
          </select>
          <button onClick={t.reload}>
            <RefreshCw />
            Refresh
          </button>
        </div>
        <ErrorText text={t.error} />
        <TaskList items={t.data?.items} />
        <div className="actions foot">
          <button disabled={page === 1} onClick={() => set(page - 1)}>
            Previous
          </button>{" "}
          Page {page}{" "}
          <button disabled={!t.data?.more} onClick={() => set(page + 1)}>
            Next
          </button>
        </div>
      </section>
    </>
  );
}
function ModelPicker({
  models,
  idx,
  select,
}: {
  models: Model[];
  idx: number;
  select: (i: number) => void;
}) {
  return (
    <label>
      Model
      <select
        aria-label="Model"
        value={idx}
        onChange={(e) => select(Number(e.target.value))}
      >
        {["video", "image", "audio"].map((k) => (
          <optgroup key={k} label={k.toUpperCase()}>
            {models.map(
              (m, i) =>
                m.schema.media === k && (
                  <option key={m.id} value={i}>
                    {m.name} · {Object.keys(m.schema.branches).join("/")} ·{" "}
                    {m.id}
                  </option>
                ),
            )}
          </optgroup>
        ))}
      </select>
    </label>
  );
}

function Dynamic({
  m,
  docs = false,
  done,
}: {
  m: Model;
  docs?: boolean;
  done?: (id: string) => void;
}) {
  const modes = Object.keys(m.schema.branches);
  const [mode, set] = useState(m.schema.default_mode || modes[0]);
  return (
    <>
      <label>
        Mode
        <select value={mode} onChange={(e) => set(e.target.value)}>
          {modes.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      <Parameters key={mode} {...{ m, mode, docs, done }} />
    </>
  );
}

function Parameters({
  m,
  mode,
  docs,
  done,
}: {
  m: Model;
  mode: string;
  docs: boolean;
  done?: (id: string) => void;
}) {
  const [language, setLanguage] = useState("校验 cURL");
  const { live, me } = useContext(ctx);
  const b = m.schema.branches[mode],
    fields = b.fields;
  const [values, update] = useState<Record<string, any>>(() =>
    Object.fromEntries(
      Object.entries(b.example).filter(
        ([k]) =>
          docs ||
          (!fields[k].asset &&
            !["voice_id", "text", "prompt", "draft_parent"].includes(k)),
      ),
    ),
  );
  const [error, fail] = useState(""),
    [message, notify] = useState(""),
    [busy, wait] = useState(false);
  const body = {
    model: m.id,
    mode,
    schema_version: m.version,
    model_parameters: values,
  };
  function change(k: string, v: any) {
    update({
      ...values,
      [k]: v,
      ...(k === "voice_id" ? { language: "" } : {}),
    });
    fail("");
    notify("");
  }
  async function pick(k: string, files: FileList | null) {
    if (!files?.length) return;
    wait(true);
    try {
      const ids = [];
      for (const file of Array.from(files)) {
        const form = new FormData();
        form.append("file", file);
        ids.push((await api("/v1/assets", "POST", form)).id);
      }
      change(k, fields[k].type === "array" ? ids : ids[0]);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function send(create: boolean) {
    wait(true);
    fail("");
    notify("");
    try {
      const res = await api("/v1/generations/validate", "POST", body);
      if (!create) {
        notify("本地校验通过 · " + res.version + " · 未提交生成");
        return;
      }
      const headers: Record<string, string> = {
        "Idempotency-Key": crypto.randomUUID(),
      };
      if (live) {
        if (res.assets && !confirm("向 Lumina 暂存所选素材并估算费用？"))
          return;
        const q = await api("/admin/estimate", "POST", body);
        if (
          !confirm(
            (b.workflow?.parent
              ? "确认已查看此草稿并单独批准 1 次高清定稿？预计 "
              : "提交 1 次真实生成？预计 ") +
              q.estimate +
              " credits，余额 " +
              q.available +
              "\n" +
              JSON.stringify(body, null, 2),
          )
        )
          return;
        headers["X-Approval"] = q.quote;
      }
      done?.((await api(m.schema.endpoint, "POST", body, headers)).id);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const json = JSON.stringify(body, null, 2);
  return (
    <div className="dynamic">
      <p className="mono">
        {m.schema.media} · {m.version} · {b.task_type || b.shape || mode}
      </p>
      {b.workflow && <p>{b.workflow.reason}</p>}
      {b.billing === "per_second" && (
        <p>按秒收费，无法预先确认总价，仅开放本地校验。</p>
      )}
      <ErrorText text={b.reason || error} />
      {Object.keys(fields)
        .sort(
          (a, c) =>
            Number(b.required.includes(c)) - Number(b.required.includes(a)),
        )
        .map((k) => {
          const f = fields[k],
            v = values[k],
            choices = f.enum || (f.type === "boolean" ? [true, false] : null);
          const langs = fields.voice_id?.voices?.[values.voice_id]?.languages;
          return (
            <label key={k}>
              {k}
              {b.required.includes(k) ? " *" : ""}
              <small>
                {f.type} {f.minimum != null ? "≥ " + f.minimum : ""}{" "}
                {f.maximum != null ? "≤ " + f.maximum : ""}{" "}
                {f.minLength ? "min " + f.minLength : ""}{" "}
                {f.maxLength ? "max " + f.maxLength : ""}{" "}
                {f.sizes && (
                  <span>
                    {f.sizes.join(" / ")} · WIDTHxHEIGHT ·{" "}
                    {f.dimensions.min_dimension}–{f.dimensions.max_dimension} px
                    · {JSON.stringify(f.dimensions.rules)}
                  </span>
                )}
                {f.description}
              </small>
              {k in b.fixed ? (
                <code>{JSON.stringify(b.fixed[k])} · fixed</code>
              ) : docs ? (
                <small>
                  {f.asset
                    ? "asset ID · " + f.accept.join(" + ")
                    : choices?.join(" / ")}{" "}
                  {f.default !== undefined
                    ? " · default " + JSON.stringify(f.default)
                    : ""}
                </small>
              ) : f.asset ? (
                <>
                  <input
                    type="file"
                    multiple={f.type === "array"}
                    disabled={busy || !me.writes}
                    accept={f.accept
                      .map(
                        (x: string) =>
                          ({
                            img: "image/jpeg,image/png",
                            audio: "audio/mpeg,audio/wav",
                            video: "video/mp4",
                          })[x],
                      )
                      .join(",")}
                    onChange={(e) => pick(k, e.target.files)}
                  />
                  <small>
                    {v ? JSON.stringify(v) : "Local · 8 MiB / file"}
                  </small>
                  {v && (
                    <button onClick={() => change(k, undefined)}>Clear</button>
                  )}
                </>
              ) : choices ? (
                <select
                  aria-label={k}
                  value={v === undefined ? "" : JSON.stringify(v)}
                  onChange={(e) =>
                    change(
                      k,
                      e.target.value ? JSON.parse(e.target.value) : undefined,
                    )
                  }
                >
                  <option value="">Select…</option>
                  {choices.map((x: any) => (
                    <option
                      key={String(x)}
                      value={JSON.stringify(x)}
                      disabled={
                        k === "language" && x && langs && !langs.includes(x)
                      }
                    >
                      {f.voices?.[x]?.name
                        ? f.voices[x].name + " · " + x
                        : x === ""
                          ? "Auto"
                          : String(x)}
                    </option>
                  ))}
                </select>
              ) : ["prompt", "text", "negative_prompt"].includes(k) ? (
                <textarea
                  aria-label={k}
                  rows={4}
                  maxLength={f.maxLength}
                  value={v ?? ""}
                  onChange={(e) => change(k, e.target.value || undefined)}
                />
              ) : (
                <input
                  aria-label={k}
                  type={f.type === "string" ? "text" : "number"}
                  step={f.step || (f.type === "integer" ? 1 : "any")}
                  min={f.minimum}
                  max={f.maximum}
                  value={v ?? ""}
                  onChange={(e) =>
                    change(
                      k,
                      e.target.value === ""
                        ? undefined
                        : f.type === "string"
                          ? e.target.value
                          : Number(e.target.value),
                    )
                  }
                />
              )}
            </label>
          );
        })}
      <h3>POST {m.schema.endpoint}</h3>
      {docs ? (
        <>
          <p>
            <a
              href={me.base + "/v1/models/" + m.id + "/openapi.json"}
              target="_blank"
              rel="noreferrer"
            >
              OpenAPI · {m.name} ↗
            </a>
            <br />
            Replace ast_* and &lt;select_voice_id&gt; with your own values. POST
            to /v1/generations/validate for local validation. For generation use
            the endpoint above with Idempotency-Key and a separate one-use
            X-Approval for each Live task. Request a quote as the signed-in
            owner via POST /admin/estimate with X-Gateway-Key-Id set to the
            target Key ID. Poll GET /v1/generations/&#123;id&#125; and read
            output.urls.
          </p>
          <label>
            调用示例
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
            >
              <option>校验 cURL</option>
              <option>校验 Python</option>
              <option>校验 Node.js</option>
            </select>
          </label>
          <Code
            value={codeExample(
              language,
              me.base + "/v1/generations/validate",
              json,
              false,
              live,
            )}
          />
          <details>
            <summary>Schema · {mode}</summary>
            <Code value={JSON.stringify(b, null, 2)} />
          </details>
        </>
      ) : (
        <>
          <details>
            <summary>Request preview</summary>
            <Code value={json} />
          </details>
          <p>{message}</p>
          <div className="actions">
            <button disabled={busy || !!b.reason} onClick={() => send(false)}>
              本地校验
            </button>
            {me.writes && b.billing !== "per_second" && (
              <button
                className="primary"
                disabled={busy || !!b.reason}
                onClick={() => send(true)}
              >
                {live ? "Estimate & review" : "Generate"}
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
function CatalogDocs() {
  const models = useData("/v1/models", 10000);
  const [idx, select] = useState(0);
  const data = models.data?.filter(
    (m: Model) => Object.keys(m.schema.branches).length,
  );
  const m = data?.[idx];
  return m ? (
    <section>
      <h2>Model parameters</h2>
      <ModelPicker models={data} {...{ idx, select }} />
      <Dynamic key={m.id + m.version} m={m} docs />
    </section>
  ) : null;
}

function Playground() {
  const { live, tr, me } = useContext(ctx);
  const models = useData("/v1/models", 10000),
    history = useData(route + "?limit=4", 10000);
  const [idx, select] = useState(0),
    [input, update] = useState<Record<string, string | number>>({}),
    [prompt, write] = useState(""),
    [asset, upload] = useState(""),
    [task, set] = useState(""),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const m: Model = models.data?.[idx],
    options = m?.schema.options || {};
  const fields = Object.fromEntries(
    Object.entries(options).map(([k, v]) => [k, input[k] ?? v[0]]),
  );
  const image = fields.mode === "image-to-video";
  const body = {
    model: m?.id,
    schema_version: m?.version,
    ...fields,
    prompt,
    reference_assets: image && asset ? [asset] : [],
    ...(!live ? { scenario: input.scenario || "success" } : {}),
  };
  async function pick(f?: File) {
    if (!f) return;
    upload("");
    wait(true);
    fail("");
    const data = new FormData();
    data.append("file", f);
    try {
      upload((await api("/v1/assets", "POST", data)).id);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function generate() {
    wait(true);
    fail("");
    try {
      const headers: Record<string, string> = {
        "Idempotency-Key": crypto.randomUUID(),
      };
      if (live) {
        if (
          image &&
          !confirm("Stage the selected reference with Lumina for estimation?")
        )
          return;
        const q = await api("/admin/estimate", "POST", body);
        if (
          !confirm(
            "LIVE · Submit 1 video? Estimated " +
              q.estimate +
              " credits. Available " +
              q.available +
              ". Random seed, audio on.\n" +
              JSON.stringify(body, null, 2),
          )
        )
          return;
        headers["X-Approval"] = q.quote;
      }
      const t = await api(m.schema.endpoint, "POST", body, headers);
      set(t.id);
      history.reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <Title
        text={tr("Playground", "生成工作台")}
        sub={
          live
            ? me.writes
              ? "Live generation requires approval after estimation."
              : "Live · 只读模式 · 本地校验不会向 Lumina 上传或提交"
            : "Mock · Local test media only"
        }
      />
      {!m && me.owner && models.data ? (
        <section>
          <Link to="/connection">
            请先连接自己的 Lumina 账号并完成模型同步 →
          </Link>
        </section>
      ) : !m ? (
        <Empty>
          {models.error ||
            (models.data ? "No enabled models" : "Loading models…")}
        </Empty>
      ) : (
        <div className="work">
          <section>
            <h2>
              <PanelTop />
              Configuration
            </h2>
            <ModelPicker
              models={models.data}
              idx={idx}
              select={(i) => {
                select(i);
                update({});
                upload("");
              }}
            />
            {Object.keys(m.schema.branches).length ? (
              <Dynamic
                key={m.id + m.version}
                m={m}
                done={(id) => {
                  set(id);
                  history.reload();
                }}
              />
            ) : (
              <>
                <div className="inputs">
                  {Object.entries({
                    ...options,
                    ...(!live ? { scenario: m.schema.scenarios } : {}),
                  }).map(([k, vs]) => (
                    <label key={k}>
                      {pretty(k)}
                      <select
                        aria-label={pretty(k)}
                        value={input[k] ?? vs[0]}
                        onChange={(e) =>
                          update({ ...input, [k]: vs[e.target.selectedIndex] })
                        }
                      >
                        {vs.map((v) => (
                          <option key={v} value={v}>
                            {typeof v === "string" ? pretty(v) : v}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                </div>
                {image && (
                  <label>
                    Reference image
                    <input
                      type="file"
                      disabled={!me.writes}
                      accept="image/png,image/jpeg"
                      onChange={(e) => pick(e.target.files?.[0])}
                    />
                    <small>{asset || "PNG or JPEG · max 8 MiB"}</small>
                  </label>
                )}
                <label>
                  Prompt
                  <textarea
                    placeholder="Describe the scene, motion and camera…"
                    rows={5}
                    value={prompt}
                    onChange={(e) => write(e.target.value)}
                    maxLength={m.schema.max_prompt}
                  />
                </label>
                <small>
                  {prompt.length} / {m.schema.max_prompt}
                </small>
                <ErrorText text={error} />
                <button
                  className="primary full"
                  disabled={
                    !me.writes || busy || !prompt.trim() || (image && !asset)
                  }
                  onClick={generate}
                >
                  <Play />
                  {busy
                    ? "Working…"
                    : live
                      ? "Estimate & review"
                      : tr("Generate", "生成")}
                </button>
                <details>
                  <summary>Request preview</summary>
                  <Code value={JSON.stringify(body, null, 2)} />
                </details>
              </>
            )}
          </section>
          <div>
            {task ? (
              <Detail key={task} id={task} />
            ) : (
              <section>
                <h2>
                  <Video />
                  Output
                </h2>
                <Empty>Your result will appear here</Empty>
              </section>
            )}
            <section>
              <h2>History</h2>
              {history.data?.items.map((t: Task) => (
                <button
                  className="row history"
                  key={t.id}
                  onClick={() => set(t.id)}
                >
                  <span className="mono">{t.id.slice(0, 14)}…</span>
                  <Status value={t.status} />
                </button>
              ))}
              {!history.data?.items.length && <Empty />}
            </section>
          </div>
        </div>
      )}
    </>
  );
}
function Models() {
  const { admin, tr, me, live } = useContext(ctx);
  const { data, error, reload } = useData(
    admin ? "/admin/models" : "/v1/models",
    15000,
  );
  const canSync = admin || me.owner;
  const sync = useData(canSync ? "/admin/sync" : "", 4000);
  const [busy, set] = useState(false),
    [err, fail] = useState("");
  async function action(m?: Model) {
    set(true);
    fail("");
    try {
      await api(
        m ? "/admin/models/" + m.id + "?enabled=" + !m.enabled : "/admin/sync",
        m ? "PATCH" : "POST",
      );
      reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      set(false);
    }
  }
  return (
    <>
      <Title
        text={tr("Models", "模型")}
        sub="Versioned capabilities and validated input options."
      >
        {canSync && (
          <button
            disabled={busy || sync.data?.status === "running"}
            onClick={() => action()}
          >
            <RefreshCw />
            {busy ? "Working…" : "Sync models"}
          </button>
        )}
      </Title>
      {canSync && <SyncClock state={sync.data} />}
      <ErrorText text={error || err} />
      {data?.map((m: Model) => (
        <section key={m.id}>
          <h2>
            <Boxes />
            {m.name}
            <span className="push" />
            <Status value={m.enabled ? "active" : "disabled"} />
          </h2>
          <p className="mono">
            {m.schema.media} · {m.id} / {m.version} ·{" "}
            {Object.keys(m.schema.branches).join(" · ")}
          </p>
          {Object.keys(m.schema.options).length > 0 &&
            Object.keys(m.schema.branches).length > 0 && (
              <small>
                以下为兼容接口选项。动态 API 请展开 View
                schema，按模式查看参数。
              </small>
            )}
          {Object.entries(m.schema.options).map(([k, v]) => (
            <div className="row" key={k}>
              <b>{pretty(k)}</b>
              <span>{v.join(" · ")}</span>
            </div>
          ))}
          <div className="row">
            <small>Synced {date(m.synced_at)}</small>
            {admin && (
              <button disabled={busy} onClick={() => action(m)}>
                {m.enabled ? "Disable" : "Enable"}
              </button>
            )}
          </div>
          <SchemaExplorer
            key={m.version}
            m={m}
            base={me.base}
            live={live}
            Code={Code}
          />
        </section>
      ))}
      {!data?.length && <Empty />}
    </>
  );
}
function Connection() {
  const { live, me } = useContext(ctx);
  const { data: d, reload, error } = useData("/admin/connection", 3000);
  const [busy, wait] = useState(false),
    [err, fail] = useState("");
  const pending = busy || d?.busy;
  const statuses: Record<string, string> = {
    authorizing: "请在本机打开的 Lumina 官方窗口完成授权。",
    verifying: "正在核验身份与可用额度…",
    syncing: "正在同步个人模型与参数，通常需要 1–3 分钟。",
    ready: "已同步",
    MCP_AUTH_INVALID: "官方 Key 无效，请检查后重新绑定。",
    MCP_AUTH_EXPIRED: "官方 Key 已过期，请重新绑定。",
    CLI_TIMEOUT: "授权或请求超时，请重试或使用手动绑定。",
    CLI_BUSY: "CLI 正忙，请稍后重试。",
  };
  async function run(method: string, key?: string) {
    if (
      method === "unlink" &&
      !confirm(
        "解除平台绑定并撤销本工作区的 Gateway Key？官方 Key 仍需在 Lumina 管理。",
      )
    )
      return;
    if (
      method !== "unlink" &&
      method !== "refresh" &&
      d.connected &&
      !confirm(
        "将替换当前工作区的 Lumina 连接。切换凭证后需重新签发 Gateway Key。继续？",
      )
    )
      return;
    fail("");
    wait(true);
    try {
      await api(
        "/admin/connection",
        method === "unlink" ? "DELETE" : "POST",
        method === "unlink" ? undefined : { method, api_key: key },
      );
      reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  if (!d) return <Empty>{error || "正在读取账号…"}</Empty>;
  return (
    <>
      <Title
        text="Lumina 账号绑定"
        sub={
          live
            ? "绑定自己的官方账号，使用该账号的模型权限和额度。"
            : "Mock 工作区 · 使用模拟身份，无需真实 Key。"
        }
      />
      <section className="binding">
        <h2>
          <Network />
          {d.connected ? d.display_name || "本机 CLI 账号" : "尚未绑定"}
          <span className="push" />
          <Status value={d.connected ? "active" : "disabled"} />
        </h2>
        <p>
          {me.username} · {d.system ? "本机默认连接" : "个人工作区"}
          {d.refreshed_at ? " · " + date(d.refreshed_at) : ""}
        </p>
        <div className="accountCounts">
          {[
            ["可用额度", d.balance ?? "—"],
            ["视频", d.counts.video || 0],
            ["图片", d.counts.image || 0],
            ["音频", d.counts.audio || 0],
          ].map(([label, n]) => (
            <div key={label}>
              <small>{label}</small>
              <strong>{n}</strong>
            </div>
          ))}
        </div>
        {d.status && (
          <p role="status">
            {statuses[d.status] || "连接未更新 · " + d.status}
          </p>
        )}
        <ErrorText text={err || error} />
        {d.connected && (
          <div className="actions">
            <Link to="/playground" className="primary">
              进入 Playground <ArrowRight />
            </Link>
            <Link to="/keys">创建 Gateway Key</Link>
            {!d.system && (
              <>
                <button disabled={pending} onClick={() => run("refresh")}>
                  刷新额度和模型
                </button>
                <button disabled={pending} onClick={() => run("unlink")}>
                  解绑
                </button>
              </>
            )}
          </div>
        )}
      </section>
      {!live ? (
        <section className="binding">
          <h2>本地体验</h2>
          <p>
            模拟连接只用于测试独立工作区、模型访问和密钥管理。请勿输入真实密钥。
          </p>
          {!d.connected && (
            <button
              className="primary"
              disabled={pending}
              onClick={() => run("mock")}
            >
              连接模拟账号
            </button>
          )}
        </section>
      ) : (
        <div className="bindGrid">
          <section className="binding">
            <small className="eyebrow">01 / 官方授权</small>
            <h2>一键连接 Lumina</h2>
            {d.web ? (
              <>
                <p>
                  适用于浏览器和网关运行在同一台 Mac 上。点击后，官方 CLI
                  将在本机默认浏览器中打开 Lumina。
                </p>
                <p>
                  核对官方账号并完成授权，返回本页等待自动验证。是否需要创建密钥由官方页面决定。
                </p>
                <button
                  className="primary"
                  disabled={pending}
                  onClick={() => run("web")}
                >
                  <ArrowUpRight />
                  一键连接 Lumina
                </button>
              </>
            ) : (
              <p>当前环境不能使用本机授权回调，请使用手动绑定。</p>
            )}
            <p className="bindNote">
              官方 Key 用于连接 Lumina。接入你的应用时，请在 API Keys 创建独立的
              lg_ 密钥，按需限制模型和有效期。
            </p>
          </section>
          <section className="binding">
            <small className="eyebrow">02 / 手动绑定</small>
            <h2>使用 Lumina 官方 Key</h2>
            <ol>
              <li>
                <a
                  href={d.official_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  获取 Lumina API Key <ArrowUpRight />
                </a>
                ，登录自己的 Lumina 账号。
              </li>
              <li>
                在 API Key Management 点击 Create
                key，命名并确认。已有可用密钥也可以直接复制。
              </li>
              <li>复制完整官方 Key，粘贴到下方，点击「验证并绑定」。</li>
              <li>
                等待账号、额度和模型同步完成，再进入 Playground 或创建 Gateway
                Key。
              </li>
            </ol>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const key = String(
                  new FormData(form).get("lumina") || "",
                ).trim();
                form.reset();
                if (!key || key.startsWith("lg_")) {
                  fail("请输入 Lumina 官方 Key，不能使用 lg_ 网关密钥。");
                  return;
                }
                void run("key", key);
              }}
            >
              <label>
                Lumina 官方 API Key
                <input
                  name="lumina"
                  type="password"
                  required
                  maxLength={512}
                  autoComplete="off"
                  placeholder="粘贴官方 Key，非 lg_…"
                  disabled={pending}
                />
              </label>
              <small>
                由本机网关交给官方 CLI
                验证，凭证加密存储。不会在页面回显，也不会发起生成。
              </small>
              <button className="primary full" disabled={pending}>
                <LockKeyhole />
                {pending ? "正在连接…" : "验证并绑定"}
              </button>
            </form>
          </section>
        </div>
      )}
    </>
  );
}

function Keys() {
  const { tr, me } = useContext(ctx),
    keys = useData("/admin/keys"),
    models = useData("/v1/models");
  const [open, set] = useState(false),
    [token, show] = useState(""),
    [error, fail] = useState("");
  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    fail("");
    const f = new FormData(e.currentTarget);
    try {
      const k = await api("/admin/keys", "POST", {
        name: f.get("name"),
        rpm: Number(f.get("rpm")),
        days: Number(f.get("days")),
        models: f.getAll("models"),
      });
      show(k.key);
      keys.reload();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  async function revoke(id: string) {
    if (!confirm("Revoke this key permanently?")) return;
    try {
      await api("/admin/keys/" + id, "DELETE");
      keys.reload();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <>
      <Title
        text={tr("API Keys", "API 密钥")}
        sub={
          "API 写入" +
          (me.api_writes ? "已开启" : "已关闭") +
          " · 选择模型、每分钟请求数和有效期，完整密钥只显示一次。"
        }
      >
        <Dialog.Root
          open={open}
          onOpenChange={(v) => {
            set(v);
            show("");
            fail("");
          }}
        >
          <Dialog.Trigger className="primary" disabled={!models.data?.length}>
            <Plus />
            Create key
          </Dialog.Trigger>
          <Dialog.Portal>
            <Dialog.Overlay className="shade" />
            <Dialog.Content className="modal">
              <Dialog.Close aria-label="Close" className="close">
                <X />
              </Dialog.Close>
              <Dialog.Title>
                {token ? "Save your key" : "Create API key"}
              </Dialog.Title>
              <Dialog.Description>
                {token
                  ? "The complete key is shown only once."
                  : "Choose the allowed models and expiration."}
              </Dialog.Description>
              {token ? (
                <>
                  <Code value={token} />
                  <Dialog.Close className="primary">Done</Dialog.Close>
                </>
              ) : (
                <form onSubmit={create}>
                  <label>
                    Key name
                    <input
                      name="name"
                      maxLength={60}
                      required
                      placeholder="My integration"
                    />
                  </label>
                  <div className="inputs">
                    <label>
                      Requests / min
                      <input
                        name="rpm"
                        type="number"
                        defaultValue={60}
                        min={1}
                        max={1200}
                      />
                    </label>
                    <label>
                      Days
                      <input
                        name="days"
                        type="number"
                        defaultValue={30}
                        min={1}
                        max={365}
                      />
                    </label>
                  </div>
                  <div style={{ maxHeight: "34vh", overflow: "auto" }}>
                    {models.data?.map((m: Model) => (
                      <label className="check" key={m.id}>
                        <input
                          type="checkbox"
                          name="models"
                          value={m.id}
                          defaultChecked={m.id === "mock-video"}
                        />
                        {m.name} · {m.id}
                      </label>
                    ))}
                  </div>
                  <ErrorText text={error} />
                  <button className="primary full">Issue key</button>
                </form>
              )}
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
      </Title>
      {models.data && !models.data.length && (
        <section>
          <Link to="/connection">
            请先绑定 Lumina 账号，等待模型同步后再签发密钥 →
          </Link>
        </section>
      )}
      <ErrorText text={keys.error || error} />
      <section>
        {!keys.data?.length ? (
          <Empty>No API keys yet</Empty>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Name",
                    "Prefix",
                    "Models",
                    "RPM",
                    "Requests",
                    "Last used",
                    "Expires",
                    "Status",
                    "",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {keys.data.map((k: any) => (
                  <tr key={k.id}>
                    <td>
                      {k.name}
                      <small className="mono">{k.id}</small>
                    </td>
                    <td className="mono">{k.prefix}…</td>
                    <td>{k.models.join(", ")}</td>
                    <td>{k.rpm}</td>
                    <td>{k.requests}</td>
                    <td>{date(k.last_used)}</td>
                    <td>{date(k.expires_at)}</td>
                    <td>
                      <Status
                        value={
                          k.revoked
                            ? "revoked"
                            : k.enabled === false
                              ? "disabled"
                              : Date.parse(k.expires_at) < Date.now()
                                ? "expired"
                                : "active"
                        }
                      />
                    </td>
                    <td>
                      {!k.revoked && (
                        <button onClick={() => revoke(k.id)}>Revoke</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
function Providers() {
  const { tr } = useContext(ctx);
  const { data, error, reload } = useData("/admin/provider");
  return (
    <>
      <Title
        text={tr("Providers", "服务提供方")}
        sub="Single provider per deployment. Credentials stay on the host."
      >
        <button onClick={reload}>
          <RefreshCw />
          Refresh
        </button>
      </Title>
      <ErrorText text={error} />
      <div className="work">
        <Health provider={data} />
        {data && (
          <section>
            <h2>Runtime limits</h2>
            {Object.entries({
              version: data.version,
              "active tasks": data.active_limit,
              "submit / second": data.submit_rps,
              "poll / second": data.poll_rps,
              ...data.capabilities,
            }).map(([k, v]) => (
              <div key={k} className="row">
                <span>{pretty(k)}</span>
                <b>{String(v)}</b>
              </div>
            ))}
            <Link to="/models">
              Inspect synced models <ArrowRight />
            </Link>
          </section>
        )}
      </div>
    </>
  );
}
function Usage() {
  const { tr } = useContext(ctx),
    [days, set] = useState("7"),
    u = useData("/v1/usage?days=" + days);
  return (
    <>
      <Title
        text={tr("Usage", "用量")}
        sub="Generation outcomes by key and resolution."
      >
        <select
          aria-label="Usage range"
          value={days}
          onChange={(e) => set(e.target.value)}
        >
          {[7, 14, 30].map((n) => (
            <option value={n} key={n}>
              Last {n} days
            </option>
          ))}
        </select>
      </Title>
      <ErrorText text={u.error} />
      {u.data && (
        <>
          <Chart data={u.data.series} />
          <section>
            <h2>{u.data.total} tasks</h2>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    {[
                      "Key",
                      "Resolution",
                      "Tasks",
                      "Success",
                      "Failed",
                      "Avg. time",
                      "Est. credits",
                      "Actual",
                    ].map((k) => (
                      <th key={k}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {u.data.by_key.map((k: any, i: number) => (
                    <tr key={i}>
                      <td>
                        {k.name} {k.prefix}
                      </td>
                      <td>{k.resolution}</td>
                      <td>{k.tasks}</td>
                      <td>{k.succeeded}</td>
                      <td>{k.failed}</td>
                      <td>{k.seconds ? k.seconds + "s" : "—"}</td>
                      <td>{k.estimate ?? "—"}</td>
                      <td>{k.actual ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>— indicates unavailable usage data.</p>
          </section>
        </>
      )}
    </>
  );
}
function Logs() {
  const { tr } = useContext(ctx),
    [q, set] = useState(""),
    logs = useData("/admin/logs?q=" + encodeURIComponent(q));
  return (
    <>
      <Title
        text={tr("Logs", "日志")}
        sub="Latest 100 matching audit events."
      />
      <section>
        <input
          placeholder="Filter action, task ID or request ID"
          value={q}
          onChange={(e) => set(e.target.value)}
        />
        <ErrorText text={logs.error} />
        {logs.data?.length ? (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Action</th>
                  <th>Target</th>
                  <th>Request ID</th>
                </tr>
              </thead>
              <tbody>
                {logs.data.map((l: any, i: number) => (
                  <tr key={i}>
                    <td>{date(l.created_at)}</td>
                    <td>{l.action}</td>
                    <td className="mono">
                      {/^(vid|img|aud)_/.test(l.target) ? (
                        <Link to={"/tasks/" + l.target}>{l.target}</Link>
                      ) : (
                        l.target
                      )}
                    </td>
                    <td className="mono">{l.request_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty />
        )}
      </section>
    </>
  );
}
function Settings() {
  const { tr, me, refresh, live } = useContext(ctx),
    [msg, set] = useState("");
  const p = useData("/admin/provider");
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      await api(
        "/admin/settings",
        "PATCH",
        Object.fromEntries(
          Array.from(form.entries(), ([k, v]) => [k, Number(v)]),
        ),
      );
      set("Saved");
      refresh();
    } catch (e) {
      set((e as Error).message);
    }
  }
  return (
    <>
      <Title
        text={tr("Settings", "设置")}
        sub="Manage this workspace and local storage."
      />
      {me.tenant_id === "local" && <Deployment refresh={refresh} />}
      <div className="work">
        <section>
          <h2>Tenant policy</h2>
          <form onSubmit={save}>
            <label>
              Requests per minute
              <input
                name="rpm"
                type="number"
                min="30"
                max="1200"
                defaultValue={me.settings.rpm}
              />
            </label>
            <label>
              Active task limit
              <input
                name="active_limit"
                type="number"
                min="1"
                max={live ? 1 : 8}
                defaultValue={me.settings.active_limit}
              />
            </label>
            <label>
              Media retention (days)
              <input
                name="retention"
                type="number"
                min="1"
                max="30"
                defaultValue={me.settings.retention}
              />
            </label>
            <p>
              Expired files are removed automatically. Lowering this value also
              affects existing files.
            </p>
            <button className="primary">Save changes</button> {msg}
          </form>
        </section>
        <section>
          <h2>Workspace</h2>
          {Object.entries({
            username: me.username,
            role: me.role,
            tenant: me.tenant_id,
            storage: "Private local files",
            "available disk": (p.data?.free_gib ?? "…") + " GiB",
            endpoint: me.base,
          }).map(([k, v]) => (
            <div className="row" key={k}>
              <span>{pretty(k)}</span>
              <b>{String(v)}</b>
            </div>
          ))}
        </section>
      </div>
    </>
  );
}
function Docs() {
  const { me, live, tr } = useContext(ctx);
  const [tab, set] = useState("curl");
  const body = JSON.stringify({
    model: "mock-video",
    mode: "text-to-video",
    prompt: "Waves at sunset",
    duration: 3,
    resolution: "480p",
    aspect_ratio: "16:9",
  });
  const base = me.base + "/v1/videos/generations";
  const examples: Record<string, string> = {
    curl:
      `curl -H "Authorization: Bearer $LUMINA_KEY" ${me.base}/v1/models` +
      (live
        ? ""
        : `
curl -H "Authorization: Bearer $LUMINA_KEY" -H "Idempotency-Key: $(uuidgen)" --json '${body}' ${base}
# Set TASK_ID to the returned id
curl -H "Authorization: Bearer $LUMINA_KEY" ${base}/$TASK_ID`),
    Python:
      `import os, httpx, uuid
c = httpx.Client(headers={"Authorization": "Bearer " + os.environ["LUMINA_KEY"]})
print(c.get("${me.base}/v1/models").json())` +
      (live
        ? ""
        : `
r = c.post("${base}", json=${body}, headers={"Idempotency-Key": str(uuid.uuid4())})
print(c.get("${base}/" + r.json()["id"]).json())`),
    JavaScript:
      `const headers = {Authorization: 'Bearer '+process.env.LUMINA_KEY}
console.log(await (await fetch('${me.base}/v1/models',{headers})).json())` +
      (live
        ? ""
        : `
const t = await (await fetch('${base}', {method:'POST',headers:{...headers,'Content-Type':'application/json','Idempotency-Key':crypto.randomUUID()},body:JSON.stringify(${body})})).json()
console.log(await (await fetch('${base}/'+t.id,{headers})).json())`),
  };
  return (
    <>
      <Title text={tr("API Documentation", "API 文档")} sub="REST · v1">
        <a
          className="primary"
          target="_blank"
          href={me.base + "/swagger"}
          rel="noreferrer"
        >
          OpenAPI <ArrowUpRight />
        </a>
      </Title>
      <section>
        <h2>Authentication</h2>
        <p>
          Set LUMINA_KEY in your local environment. Pass the key as a Bearer
          token. Never embed it in browser code.
        </p>
        <div className="actions">
          {Object.keys(examples).map((k) => (
            <button
              key={k}
              onClick={() => set(k)}
              className={k === tab ? "selected" : ""}
            >
              {k}
            </button>
          ))}
        </div>
        <Code value={examples[tab]} />
        <p>Use Python with httpx or Node.js 22 with ES modules.</p>
      </section>
      <CatalogDocs />
      <section>
        <h2>Video workflow</h2>
        <p>
          GET /v1/models returns aliases and options. POST /v1/assets with a
          multipart file field named file. Use its id in reference_assets for
          image-to-video.
        </p>
        <p>
          POST /v1/videos/generations returns 202. Reuse the same
          Idempotency-Key for the same request. Live requests require an
          approved quote in X-Approval. Poll GET {route}/{"{id}"} and fetch
          output.url within five minutes.
        </p>
        <h3>Error codes</h3>
        <p>
          401 invalid credentials · 403 denied · 409 conflict · 413 oversized
          request · 422 unsupported input · 429 rate limit (see Retry-After) ·
          503 dependency unavailable.
        </p>
        <p>
          Never resubmit an unknown submission. Ask an administrator to
          reconcile it.
        </p>
      </section>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
