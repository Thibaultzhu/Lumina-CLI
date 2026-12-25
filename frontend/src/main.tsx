import { localMessage } from "./messages";
import {
  useLocale,
  LocaleProvider,
  LanguagePicker,
  type Translate,
} from "./locale";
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
import {
  SchemaExplorer,
  codeExample,
  modeTitle,
  fieldTitle,
  schemaReason,
} from "./SchemaExplorer";

import { Deployment, SyncClock } from "./Deployment";
import Control from "./Control";
const links = [
  ["overview", "Overview", "概览", LayoutDashboard],
  ["playground", "Playground", "生成工作台", Clapperboard],
  ["models", "Models", "模型", Boxes],
  ["tasks", "Tasks", "任务", ListVideo],
  ["connection", "Lumina account", "Lumina 账号", Network],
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
  disabled: "已停用",
  expired: "已过期",
  mode: "模式",
  resolution: "分辨率",
  scenario: "模拟场景",
  duration: "时长",
  aspect_ratio: "宽高比",
  frames: "帧数",
  seed: "随机种子",
  with_audio: "生成音频",
  "text-to-video": "文生视频",
  "image-to-video": "图生视频",
  version: "版本",
  "active tasks": "执行中任务",
  "submit / second": "每秒提交",
  "poll / second": "每秒轮询",
  username: "用户名",
  role: "角色",
  tenant: "租户",
  storage: "存储",
  "available disk": "可用空间",
  endpoint: "接口地址",
  admin: "管理员",
  user: "用户",
  success: "成功",
  normal: "正常",
  timeout: "超时",
};
const ctx = createContext<any>({});
const date = (tr: Translate, d: string) =>
  d
    ? new Date(d).toLocaleString(tr("en", "zh-CN"), {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";
const pretty = (tr: Translate, v: string) => {
  const name = v.replaceAll("_", " ").replace(/^./, (s) => s.toUpperCase());
  return Object.hasOwn(labels, v) ? tr(name, labels[v]) : name;
};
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
  const { tr } = useLocale();
  return (
    <span className={"badge " + value}>
      <i />
      {pretty(tr, value)}
    </span>
  );
}
function CopyButton({ value }: { value: string }) {
  const { tr } = useLocale();

  const [ok, set] = useState(false);
  return (
    <button
      aria-label={tr("Copy", "复制")}
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        set(true);
        setTimeout(() => set(false), 1500);
      }}
    >
      {ok ? <Check /> : <Copy />}
      {ok ? tr("Copied", "已复制") : tr("Copy", "复制")}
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
  const { tr } = useLocale();

  return (
    <div className="empty">
      <Layers />
      {children || tr("No records yet", "暂无记录")}
    </div>
  );
}
function ErrorText({ text }: { text: string }) {
  const { tr } = useLocale();
  return text ? <p role="alert">{localMessage(tr, text)}</p> : null;
}
function Login({ reload }: { reload: () => void }) {
  const { tr } = useLocale();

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
            {tr("Media infrastructure.", "多媒体基础设施")}
            <br />
            {tr("One gateway.", "统一接入网关")}
          </h1>
          <p>
            {tr(
              "Manage models, generation tasks and access.",
              "集中管理模型、生成任务与访问权限。",
            )}
          </p>
        </div>
      </div>
      <form onSubmit={submit}>
        <LanguagePicker />
        <Logo />
        <small className="eyebrow">
          {tr("API GATEWAY /", "API 网关 /")}{" "}
          {health.data?.mode === "mock"
            ? "MOCK"
            : health.data
              ? "LIVE"
              : "LOCAL"}
        </small>
        <h1>
          {signup
            ? tr("Create personal account", "创建个人账号")
            : tr("Sign in", "登录")}
        </h1>
        <p>
          {signup
            ? tr(
                "Each account has a private workspace. Connect your own Lumina account after registration.",
                "每个账号拥有独立工作区。注册后绑定自己的 Lumina。",
              )
            : health.data?.registration === false
              ? tr(
                  "Registration is closed. Sign in with your assigned account.",
                  "此部署已关闭自助注册，请使用分配的账号。",
                )
              : tr(
                  "Sign in or create a personal account to get started.",
                  "使用平台账号登录，首次使用请创建个人账号。",
                )}
        </p>
        <label>
          {tr("Username", "用户名")}
          <input
            name="username"
            autoComplete="username"
            key={String(signup)}
            defaultValue={signup ? "" : "admin"}
            pattern={signup ? "[a-zA-Z0-9][a-zA-Z0-9_.\\-]{2,47}" : undefined}
            placeholder={
              signup
                ? tr(
                    "3–48 letters, digits, dots, hyphens or underscores",
                    "3–48 位英文字母、数字、点、横线或下划线",
                  )
                : ""
            }
            required
          />
        </label>
        <label>
          {tr("Password", "密码")}
          <input
            name="password"
            type="password"
            key={String(signup)}
            minLength={signup ? 12 : 1}
            autoComplete={signup ? "new-password" : "current-password"}
            placeholder={
              signup
                ? tr("At least 12 characters", "至少 12 个字符")
                : tr("Enter your password", "请输入密码")
            }
            required
          />
        </label>
        <ErrorText text={error || health.error} />
        <button className="primary" disabled={busy}>
          {busy
            ? tr("Please wait…", "请稍候…")
            : signup
              ? tr("Create account and continue", "创建账号并继续")
              : tr("Sign in", "登录")}{" "}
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
            {signup
              ? tr("Back to sign in", "返回登录")
              : tr("Create personal account", "创建个人账号")}
          </button>
        )}{" "}
        <p className="hint">
          <LockKeyhole />
          {tr(
            "Do not enter a Lumina API Key here.",
            "请勿在这里输入 Lumina API Key。",
          )}
        </p>
      </form>
    </main>
  );
}
function App() {
  const me = useData("/admin/me", 5000);
  const { zh, tr } = useLocale();
  const [dark, theme] = useState(() => {
      try {
        return localStorage.theme === "dark";
      } catch {
        return false;
      }
    }),
    [open, menu] = useState(false);
  const path = useLocation().pathname.split("/")[1] || "overview";

  const nav = links.find((n) => n[0] === path) || links[0];
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    try {
      localStorage.theme = dark ? "dark" : "light";
    } catch {
      /* Storage disabled */
    }
  }, [dark]);
  if (!me.data || me.error)
    return me.error ? (
      <Login reload={me.reload} />
    ) : (
      <Empty>{tr("Connecting…", "正在连接…")}</Empty>
    );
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
            aria-label={tr("Close menu", "关闭菜单")}
          />
        )}
        <aside className={open ? "open" : ""}>
          <Logo />
          <div className="workspace">
            <div className="square">
              <Command />
            </div>
            <div>
              <b>
                {me.data.tenant_id === "local"
                  ? tr("Local workspace", "本地工作区")
                  : tr("Personal workspace", "个人工作区")}
              </b>
              <small>
                {me.data.settings.name} · {pretty(tr, me.data.role)}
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
              <small>
                {admin ? tr("Administrator", "管理员") : tr("Member", "成员")}
              </small>
            </div>
            <button
              aria-label={tr("Sign out", "退出登录")}
              title={tr("Sign out", "退出登录")}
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
              aria-label={tr("Menu", "菜单")}
              onClick={() => menu(!open)}
            >
              <Menu />
            </button>
            <span className="crumb">
              {tr("API Gateway", "API 网关")} <ChevronRight />
            </span>
            {tr(nav[1], nav[2])}
            <div className="push" />
            <span className={"mode " + (live ? "live" : "")}>
              <i />
              {live ? "LIVE" : "MOCK"}
              {me.data.gate && !me.data.gate.enabled
                ? tr(" · Read only", " · 只读")
                : ""}
            </span>
            <LanguagePicker />
            <button
              aria-label={tr("Theme", "主题")}
              onClick={() => theme(!dark)}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
          </header>
          <main className="page" key={path}>
            {allowed(path) ? (
              pages[path] || <Overview />
            ) : (
              <Empty>
                {tr("Administrator access required", "需要管理员权限")}
              </Empty>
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
  const { tr } = useLocale();

  const { live } = useContext(ctx);
  return (
    <section>
      <h2>
        <Server />
        {tr("Provider health", "服务状态")}
      </h2>
      {!p ? (
        <Empty>{tr("Checking…", "正在检查…")}</Empty>
      ) : (
        <>
          <div className="row">
            <b>{live ? "Lumina CLI" : "MockProvider"}</b>
            <Status value={p.status} />
          </div>
          {Object.entries(p.dependencies).map(([k, v]) => (
            <div className="row" key={k}>
              <span>{pretty(tr, k)}</span>
              <span className={v ? "green" : "red"}>
                {v ? tr("Online", "在线") : tr("Offline", "离线")}
              </span>
            </div>
          ))}
        </>
      )}
    </section>
  );
}
function Chart({ data }: { data: any[] }) {
  const { tr } = useLocale();

  return (
    <section className="chart">
      <h2>
        <Activity />
        {tr("Generation activity", "生成趋势")}
      </h2>
      <div className="legend">
        <i />
        {tr("Total tasks", "任务总数")} <i />
        {tr("Succeeded", "已成功")}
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
            name={tr("Total tasks", "任务总数")}
            stroke="#7660f5"
            fill="url(#fade)"
            strokeWidth={3}
          />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="succeeded"
            name={tr("Succeeded", "已成功")}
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
  if (!d)
    return (
      <Empty>
        {localMessage(tr, u.error) ||
          tr("Loading workspace…", "正在加载工作区…")}
      </Empty>
    );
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
          [
            Activity,
            tr("API requests", "API 请求"),
            d.requests,
            tr("All time · API keys", "累计 · API 密钥"),
          ],
          [
            Layers,
            tr("Tasks", "任务"),
            d.total,
            d.queued +
              tr(" queued · ", " 排队 · ") +
              d.active +
              tr(" active", " 执行中"),
          ],
          [
            CheckCircle2,
            tr("Success rate", "成功率"),
            completed
              ? ((d.succeeded / completed) * 100).toFixed(1) + "%"
              : "—",
            d.succeeded +
              tr(" succeeded · ", " 成功 · ") +
              d.failed +
              tr(" failed", " 失败"),
          ],
          [
            Timer,
            tr("Avg. duration", "平均耗时"),
            d.seconds ? d.seconds + "s" : "—",
            tr("End to end", "端到端"),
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
          {d.attention} {tr("tasks need review", "个任务需要核对")}{" "}
          <ArrowRight />
        </Link>
      )}
      <div className={admin ? "split" : ""}>
        <Chart data={d.series} />
        {admin && <Health provider={p.data} />}
      </div>
      <section>
        <h2>
          {tr("Recent tasks", "最近任务")}
          <Link to="/tasks" className="right">
            {tr("View all", "查看全部")} <ArrowRight />
          </Link>
        </h2>
        <TaskList items={tasks.data?.items} />
      </section>
      {!live && (
        <p className="hint">
          {tr(
            "Mock mode · All outputs use the local test clip. No Lumina credits are used.",
            "模拟模式 · 仅使用本地测试素材，不消耗 Lumina 额度。",
          )}
        </p>
      )}
    </>
  );
}
function TaskList({ items }: { items?: Task[] }) {
  const { tr } = useLocale();

  if (!items?.length)
    return (
      <Empty>
        {items
          ? tr("No matching tasks", "没有匹配的任务")
          : tr("Loading…", "加载中…")}
      </Empty>
    );
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {[
              tr("Task ID", "任务 ID"),
              tr("Model", "模型"),
              tr("Mode", "模式"),
              tr("Status", "状态"),
              tr("Created", "创建时间"),
              "",
            ].map((k) => (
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
              <td>{pretty(tr, t.request_payload.mode)}</td>
              <td>
                <Status value={t.status} />
              </td>
              <td>{date(tr, t.created_at)}</td>
              <td>
                <Link to={"/tasks/" + t.id} aria-label={tr("Details", "详情")}>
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
  const { tr } = useLocale();

  const { admin } = useContext(ctx);
  const [poll, set] = useState(1300),
    [error, fail] = useState("");
  const { data: t, reload, error: loadError } = useData(route + "/" + id, poll);
  useEffect(() => {
    if (t && done.includes(t.status)) set(0);
  }, [t]);
  if (!t || loadError)
    return <Empty>{loadError || tr("Loading task…", "正在加载任务…")}</Empty>;
  async function review(action: string) {
    const upstream_id =
      action === "attach"
        ? prompt(tr("Verified provider task ID", "已核实的上游任务 ID"))
        : "";
    if (
      upstream_id === null ||
      !confirm(
        tr(
          "Apply this review decision? No generation will be submitted.",
          "确认执行此核对操作？不会提交新的生成任务。",
        ),
      )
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
        {tr("Output", "输出结果")} <span className="push" />
        <Status value={t.status} />
      </h2>
      {t.output ? (
        <>
          {t.output.urls.map((url: string, i: number) => (
            <div key={i}>
              {t.media === "audio" ? (
                <audio controls src={url} />
              ) : t.media === "image" ? (
                <img src={url} alt={tr("Output ", "输出结果 ") + (i + 1)} />
              ) : (
                <video controls playsInline preload="metadata" src={url} />
              )}
              {i > 0 && (
                <a href={url + "&download=true"} download>
                  {tr("Download", "下载")} {i + 1}
                </a>
              )}
            </div>
          ))}
          <div className="row">
            <a href={t.output.url + "&download=true"} download>
              <Download />
              {tr("Download", "下载")} {t.media}
            </a>
            <button onClick={reload}>
              <RefreshCw />
              {tr("Renew link", "刷新链接")}
            </button>
          </div>
        </>
      ) : (
        <Empty>
          {localMessage(tr, t.error?.message || "") ||
            (t.status === "succeeded"
              ? tr("File expired", "文件已过期")
              : tr("Waiting for output…", "等待结果…"))}
        </Empty>
      )}
      <ErrorText text={error || t.error?.code} />
      <div className="actions">
        {admin && t.status === "submission_unknown" && (
          <>
            <button onClick={() => review("attach")}>
              {tr("Attach verified ID", "关联已核实的 ID")}
            </button>
            <button onClick={() => review("close")}>
              {tr("Close after review", "核对后关闭")}
            </button>
          </>
        )}
        {admin && t.status === "review" && (
          <button onClick={() => review("resume_poll")}>
            {tr("Resume polling", "恢复轮询")}
          </button>
        )}
        {admin && t.status === "download_failed" && (
          <button onClick={() => review("retry_download")}>
            {tr("Retry download", "重试下载")}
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
      <h3>{tr("Timeline", "时间线")}</h3>
      {t.events
        .filter(
          (v: any, i: number) =>
            v.status !== t.events[i - 1]?.status || v.reason,
        )
        .map((ev: any, i: number) => (
          <div className="event" key={i}>
            <Status value={ev.status.toLowerCase()} />
            <small>
              {ev.reason}{" "}
              {new Date(ev.created_at).toLocaleTimeString(tr("en", "zh-CN"))}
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
        <Link to="/tasks">{tr("← All tasks", "← 全部任务")}</Link>
        <Detail key={id} id={id} />
      </>
    );
  return (
    <>
      <Title
        text={tr("Tasks", "任务")}
        sub={tr(
          "Inspect state transitions and delivered files.",
          "查看任务状态变化与交付文件。",
        )}
      />
      <section>
        <div className="actions">
          <input
            placeholder={tr(
              "Search task, model or request ID",
              "搜索任务、模型或请求 ID",
            )}
            value={q}
            onChange={(e) => {
              search(e.target.value);
              set(1);
            }}
          />
          <select
            aria-label={tr("Status", "状态")}
            value={s}
            onChange={(e) => {
              filter(e.target.value);
              set(1);
            }}
          >
            <option value="">{tr("All states", "全部状态")}</option>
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
                {pretty(tr, v)}
              </option>
            ))}
          </select>
          <button onClick={t.reload}>
            <RefreshCw />
            {tr("Refresh", "刷新")}
          </button>
        </div>
        <ErrorText text={t.error} />
        <TaskList items={t.data?.items} />
        <div className="actions foot">
          <button disabled={page === 1} onClick={() => set(page - 1)}>
            {tr("Previous", "上一页")}
          </button>{" "}
          {tr("Page", "页码")} {page}{" "}
          <button disabled={!t.data?.more} onClick={() => set(page + 1)}>
            {tr("Next", "下一页")}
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
  const { tr } = useLocale();

  return (
    <label>
      {tr("Model", "模型")}
      <select
        aria-label={tr("Model", "模型")}
        value={idx}
        onChange={(e) => select(Number(e.target.value))}
      >
        {["video", "image", "audio"].map((k) => (
          <optgroup
            key={k}
            label={tr(
              k.toUpperCase(),
              (
                { video: "视频", image: "图片", audio: "音频" } as Record<
                  string,
                  string
                >
              )[k],
            )}
          >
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
  const { tr } = useLocale();

  const modes = Object.keys(m.schema.branches);
  const [mode, set] = useState(m.schema.default_mode || modes[0]);
  return (
    <>
      <label>
        {tr("Mode", "模式")}
        <select value={mode} onChange={(e) => set(e.target.value)}>
          {modes.map((k) => (
            <option key={k} value={k}>
              {modeTitle(tr, k)}
            </option>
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
  const { tr } = useLocale();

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
        notify(res.version);
        return;
      }
      const headers: Record<string, string> = {
        "Idempotency-Key": crypto.randomUUID(),
      };
      if (live) {
        if (
          res.assets &&
          !confirm(
            tr(
              "Stage selected assets with Lumina and estimate cost?",
              "向 Lumina 暂存所选素材并估算费用？",
            ),
          )
        )
          return;
        const q = await api("/admin/estimate", "POST", body);
        if (
          !confirm(
            (b.workflow?.parent
              ? tr(
                  "Have you reviewed the draft and approved one HD final? Estimated cost ",
                  "确认已查看此草稿并单独批准 1 次高清定稿？预计 ",
                )
              : tr(
                  "Submit one paid generation? Estimated cost ",
                  "提交 1 次真实生成？预计 ",
                )) +
              q.estimate +
              tr(" credits, available ", " credits，余额 ") +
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
      {b.workflow && <p>{schemaReason(tr, b.workflow.reason)}</p>}
      {b.billing === "per_second" && (
        <p>
          {tr(
            "Billed per second. Only local validation is available because the total cost is unknown.",
            "按秒收费，无法预先确认总价，仅开放本地校验。",
          )}
        </p>
      )}
      <ErrorText text={schemaReason(tr, b.reason) || error} />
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
                {f.minLength ? tr("min ", "最少 ") + f.minLength : ""}{" "}
                {f.maxLength ? tr("max ", "最多 ") + f.maxLength : ""}{" "}
                {f.sizes && (
                  <span>
                    {f.sizes.join(" / ")} {tr("· WIDTHxHEIGHT ·", "· 宽x高 ·")}{" "}
                    {f.dimensions.min_dimension}–{f.dimensions.max_dimension} px
                    · {JSON.stringify(f.dimensions.rules)}
                  </span>
                )}
                {fieldTitle(tr, k) || f.description}
              </small>
              {k in b.fixed ? (
                <code>
                  {JSON.stringify(b.fixed[k])} {tr("· fixed", "· 固定")}
                </code>
              ) : docs ? (
                <small>
                  {f.asset
                    ? tr("asset ID · ", "素材 ID · ") + f.accept.join(" + ")
                    : choices?.join(" / ")}{" "}
                  {f.default !== undefined
                    ? tr(" · default ", " · 默认 ") + JSON.stringify(f.default)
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
                    {v
                      ? JSON.stringify(v)
                      : tr("Local · 8 MiB / file", "本地 · 每个文件 8 MiB")}
                  </small>
                  {v && (
                    <button onClick={() => change(k, undefined)}>
                      {tr("Clear", "清除")}
                    </button>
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
                  <option value="">{tr("Select…", "请选择…")}</option>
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
                          ? tr("Auto", "自动")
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
            {tr(
              "Replace ast_* and <select_voice_id> with your own values. POST to /v1/generations/validate for local validation. For generation use the endpoint above with Idempotency-Key and a separate one-use X-Approval for each Live task. Request a quote as the signed-in owner via POST /admin/estimate with X-Gateway-Key-Id set to the target Key ID. Poll GET /v1/generations/{id} and read output.urls.",
              "将 ast_* 和 <select_voice_id> 替换为自己的值。调用 POST /v1/generations/validate 进行本地校验。生成时使用上述端点并提供 Idempotency-Key。每次真实生成需要独立的一次性 X-Approval。工作区所有者登录后调用 POST /admin/estimate，将 X-Gateway-Key-Id 设为目标密钥 ID。轮询 GET /v1/generations/{id} 并读取 output.urls。",
            )}
          </p>
          <label>
            {tr("API examples", "调用示例")}
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
            >
              <option value="校验 cURL">
                {tr("Validate cURL", "校验 cURL")}
              </option>
              <option value="校验 Python">
                {tr("Validate Python", "校验 Python")}
              </option>
              <option value="校验 Node.js">
                {tr("Validate Node.js", "校验 Node.js")}
              </option>
            </select>
          </label>
          <Code
            value={codeExample(
              tr,
              language,
              me.base + "/v1/generations/validate",
              json,
              false,
              live,
            )}
          />
          <details>
            <summary>
              {tr("Schema ·", "参数定义 ·")} {mode}
            </summary>
            <Code value={JSON.stringify(b, null, 2)} />
          </details>
        </>
      ) : (
        <>
          <details>
            <summary>{tr("Request preview", "请求预览")}</summary>
            <Code value={json} />
          </details>
          <p role="status">
            {message &&
              tr("Local validation passed · ", "本地校验通过 · ") +
                message +
                tr(" · No generation submitted", " · 未提交生成")}
          </p>
          <div className="actions">
            <button disabled={busy || !!b.reason} onClick={() => send(false)}>
              {tr("Validate locally", "本地校验")}
            </button>
            {me.writes && b.billing !== "per_second" && (
              <button
                className="primary"
                disabled={busy || !!b.reason}
                onClick={() => send(true)}
              >
                {live
                  ? tr("Estimate & review", "估算并审核")
                  : tr("Generate", "生成")}
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
function CatalogDocs() {
  const { tr } = useLocale();

  const models = useData("/v1/models", 10000);
  const [idx, select] = useState(0);
  const data = models.data?.filter(
    (m: Model) => Object.keys(m.schema.branches).length,
  );
  const m = data?.[idx];
  return m ? (
    <section>
      <h2>{tr("Model parameters", "模型参数")}</h2>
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
          !confirm(
            tr(
              "Stage the selected reference with Lumina for estimation?",
              "向 Lumina 暂存所选参考素材并估价？",
            ),
          )
        )
          return;
        const q = await api("/admin/estimate", "POST", body);
        if (
          !confirm(
            tr(
              "LIVE · Submit 1 video? Estimated ",
              "Live · 确认提交一次视频生成？预计 ",
            ) +
              q.estimate +
              tr(" credits. Available ", " 额度。可用 ") +
              q.available +
              tr(". Random seed, audio on.\n", "。随机种子，开启音频。\n") +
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
              ? tr(
                  "Live generation requires approval after estimation.",
                  "真实生成需要先估价并确认。",
                )
              : tr(
                  "Live · Read only · Local validation does not upload or submit to Lumina",
                  "Live · 只读模式 · 本地校验不会向 Lumina 上传或提交",
                )
            : tr("Mock · Local test media only", "Mock · 仅使用本地测试素材")
        }
      />
      {!m && me.owner && models.data ? (
        <section>
          <Link to="/connection">
            {tr(
              "Connect your Lumina account and sync models first →",
              "请先连接自己的 Lumina 账号并完成模型同步 →",
            )}
          </Link>
        </section>
      ) : !m ? (
        <Empty>
          {models.error ||
            (models.data
              ? tr("No enabled models", "暂无已启用模型")
              : tr("Loading models…", "正在加载模型…"))}
        </Empty>
      ) : (
        <div className="work">
          <section>
            <h2>
              <PanelTop />
              {tr("Configuration", "配置")}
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
                      {pretty(tr, k)}
                      <select
                        aria-label={pretty(tr, k)}
                        value={input[k] ?? vs[0]}
                        onChange={(e) =>
                          update({ ...input, [k]: vs[e.target.selectedIndex] })
                        }
                      >
                        {vs.map((v) => (
                          <option key={v} value={v}>
                            {typeof v === "string" ? pretty(tr, v) : v}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                </div>
                {image && (
                  <label>
                    {tr("Reference image", "参考图片")}
                    <input
                      type="file"
                      disabled={!me.writes}
                      accept="image/png,image/jpeg"
                      onChange={(e) => pick(e.target.files?.[0])}
                    />
                    <small>
                      {asset ||
                        tr(
                          "PNG or JPEG · max 8 MiB",
                          "PNG 或 JPEG · 最大 8 MiB",
                        )}
                    </small>
                  </label>
                )}
                <label>
                  {tr("Prompt", "提示词")}
                  <textarea
                    placeholder={tr(
                      "Describe the scene, motion and camera…",
                      "描述场景、动作与镜头…",
                    )}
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
                    ? tr("Working…", "处理中…")
                    : live
                      ? tr("Estimate & review", "估算并审核")
                      : tr("Generate", "生成")}
                </button>
                <details>
                  <summary>{tr("Request preview", "请求预览")}</summary>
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
                  {tr("Output", "输出结果")}
                </h2>
                <Empty>
                  {tr("Your result will appear here", "结果将在这里显示")}
                </Empty>
              </section>
            )}
            <section>
              <h2>{tr("History", "历史记录")}</h2>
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
        sub={tr(
          "Versioned capabilities and validated input options.",
          "查看版本化的模型能力和已验证的输入选项。",
        )}
      >
        {canSync && (
          <button
            disabled={busy || sync.data?.status === "running"}
            onClick={() => action()}
          >
            <RefreshCw />
            {busy ? tr("Working…", "处理中…") : tr("Sync models", "同步模型")}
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
                {tr(
                  "Legacy options are listed below. Open View schema to inspect dynamic parameters by mode.",
                  "以下为兼容接口选项。动态 API 请展开 View schema，按模式查看参数。",
                )}
              </small>
            )}
          {Object.entries(m.schema.options).map(([k, v]) => (
            <div className="row" key={k}>
              <b>{pretty(tr, k)}</b>
              <span>{v.join(" · ")}</span>
            </div>
          ))}
          <div className="row">
            <small>
              {tr("Synced", "已同步")} {date(tr, m.synced_at)}
            </small>
            {admin && (
              <button disabled={busy} onClick={() => action(m)}>
                {m.enabled ? tr("Disable", "停用") : tr("Enable", "启用")}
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
  const { tr } = useLocale();

  const { live, me } = useContext(ctx);
  const { data: d, reload, error } = useData("/admin/connection", 3000);
  const [busy, wait] = useState(false),
    [err, fail] = useState("");
  const pending = busy || d?.busy;
  const statuses: Record<string, string> = {
    authorizing: tr(
      "Complete authorization in the official Lumina window on this Mac.",
      "请在本机打开的 Lumina 官方窗口完成授权。",
    ),
    verifying: tr(
      "Checking identity and available credits…",
      "正在核验身份与可用额度…",
    ),
    syncing: tr(
      "Syncing models and parameters. This usually takes 1–3 minutes.",
      "正在同步个人模型与参数，通常需要 1–3 分钟。",
    ),
    ready: tr("Synced", "已同步"),
    MCP_AUTH_INVALID: tr(
      "Invalid Lumina key. Check it and reconnect.",
      "官方 Key 无效，请检查后重新绑定。",
    ),
    MCP_AUTH_EXPIRED: tr(
      "Lumina key expired. Reconnect your account.",
      "官方 Key 已过期，请重新绑定。",
    ),
    CLI_TIMEOUT: tr(
      "Authorization or request timed out. Retry or connect manually.",
      "授权或请求超时，请重试或使用手动绑定。",
    ),
    CLI_BUSY: tr("CLI is busy. Try again later.", "CLI 正忙，请稍后重试。"),
  };
  async function run(method: string, key?: string) {
    if (
      method === "unlink" &&
      !confirm(
        tr(
          "Disconnect and revoke this workspace’s Gateway keys? Manage the official key separately at Lumina.",
          "解除平台绑定并撤销本工作区的 Gateway Key？官方 Key 仍需在 Lumina 管理。",
        ),
      )
    )
      return;
    if (
      method !== "unlink" &&
      method !== "refresh" &&
      d.connected &&
      !confirm(
        tr(
          "Replace this workspace’s Lumina connection? You will need to issue new Gateway keys after switching credentials.",
          "将替换当前工作区的 Lumina 连接。切换凭证后需重新签发 Gateway Key。继续？",
        ),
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
  if (!d)
    return <Empty>{error || tr("Loading account…", "正在读取账号…")}</Empty>;
  return (
    <>
      <Title
        text={tr("Connect a Lumina account", "Lumina 账号绑定")}
        sub={
          live
            ? tr(
                "Connect your own account to use its models and credits.",
                "绑定自己的官方账号，使用该账号的模型权限和额度。",
              )
            : tr(
                "Mock workspace · Simulated identity, no real key needed.",
                "Mock 工作区 · 使用模拟身份，无需真实 Key。",
              )
        }
      />
      <section className="binding">
        <h2>
          <Network />
          {d.connected
            ? (d.display_name === "Mock · 本地模拟"
                ? tr("Mock · Local simulation", "Mock · 本地模拟")
                : d.display_name) || tr("Local CLI account", "本机 CLI 账号")
            : tr("Not connected", "尚未绑定")}
          <span className="push" />
          <Status value={d.connected ? "active" : "disabled"} />
        </h2>
        <p>
          {me.username} ·{" "}
          {d.system
            ? tr("Default local connection", "本机默认连接")
            : tr("Personal workspace", "个人工作区")}
          {d.refreshed_at ? " · " + date(tr, d.refreshed_at) : ""}
        </p>
        <div className="accountCounts">
          {[
            [tr("Available credits", "可用额度"), d.balance ?? "—"],
            [tr("Video", "视频"), d.counts.video || 0],
            [tr("Image", "图片"), d.counts.image || 0],
            [tr("Audio", "音频"), d.counts.audio || 0],
          ].map(([label, n]) => (
            <div key={label}>
              <small>{label}</small>
              <strong>{n}</strong>
            </div>
          ))}
        </div>
        {d.status && (
          <p role="status">
            {statuses[d.status] ||
              tr("Connection not updated · ", "连接未更新 · ") + d.status}
          </p>
        )}
        <ErrorText text={err || error} />
        {d.connected && (
          <div className="actions">
            <Link to="/playground" className="primary">
              {tr("Open Playground", "进入 Playground")} <ArrowRight />
            </Link>
            <Link to="/keys">
              {tr("Create Gateway Key", "创建 Gateway Key")}
            </Link>
            {!d.system && (
              <>
                <button disabled={pending} onClick={() => run("refresh")}>
                  {tr("Refresh credits and models", "刷新额度和模型")}
                </button>
                <button disabled={pending} onClick={() => run("unlink")}>
                  {tr("Disconnect", "解绑")}
                </button>
              </>
            )}
          </div>
        )}
      </section>
      {!live ? (
        <section className="binding">
          <h2>{tr("Try locally", "本地体验")}</h2>
          <p>
            {tr(
              "Simulate workspace isolation, model access and key management. Do not enter real keys.",
              "模拟连接只用于测试独立工作区、模型访问和密钥管理。请勿输入真实密钥。",
            )}
          </p>
          {!d.connected && (
            <button
              className="primary"
              disabled={pending}
              onClick={() => run("mock")}
            >
              {tr("Connect mock account", "连接模拟账号")}
            </button>
          )}
        </section>
      ) : (
        <div className="bindGrid">
          <section className="binding">
            <small className="eyebrow">
              {tr("01 / Official authorization", "01 / 官方授权")}
            </small>
            <h2>{tr("Connect to Lumina", "一键连接 Lumina")}</h2>
            {d.web ? (
              <>
                <p>
                  {tr(
                    "Use this when your browser and gateway run on the same Mac. The official CLI opens Lumina in your default browser.",
                    "适用于浏览器和网关运行在同一台 Mac 上。点击后，官方 CLI 将在本机默认浏览器中打开 Lumina。",
                  )}
                </p>
                <p>
                  {tr(
                    "Verify the account and authorize access. Return here for automatic verification. Follow Lumina’s instructions if a key is required.",
                    "核对官方账号并完成授权，返回本页等待自动验证。是否需要创建密钥由官方页面决定。",
                  )}
                </p>
                <button
                  className="primary"
                  disabled={pending}
                  onClick={() => run("web")}
                >
                  <ArrowUpRight />
                  {tr("Connect to Lumina", "一键连接 Lumina")}
                </button>
              </>
            ) : (
              <p>
                {tr(
                  "Local authorization callbacks are unavailable here. Connect manually.",
                  "当前环境不能使用本机授权回调，请使用手动绑定。",
                )}
              </p>
            )}
            <p className="bindNote">
              {tr(
                "An official key connects Lumina. For your application, issue a separate lg_ key under API Keys and restrict models and expiry.",
                "官方 Key 用于连接 Lumina。接入你的应用时，请在 API Keys 创建独立的 lg_ 密钥，按需限制模型和有效期。",
              )}
            </p>
          </section>
          <section className="binding">
            <small className="eyebrow">
              {tr("02 / Manual connection", "02 / 手动绑定")}
            </small>
            <h2>{tr("Use an official Lumina key", "使用 Lumina 官方 Key")}</h2>
            <ol>
              <li>
                <a
                  href={d.official_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {tr("Get Lumina API Key", "获取 Lumina API Key")}{" "}
                  <ArrowUpRight />
                </a>
                {tr(
                  " and sign in to your Lumina account.",
                  "，登录自己的 Lumina 账号。",
                )}
              </li>
              <li>
                {tr(
                  "In API Key Management, select Create key, enter a name and confirm. You can also copy a valid existing key.",
                  "在 API Key Management 点击 Create key，命名并确认。已有可用密钥也可以直接复制。",
                )}
              </li>
              <li>
                {tr(
                  "Paste the full official key below and select Verify and connect.",
                  "复制完整官方 Key，粘贴到下方，点击「验证并绑定」。",
                )}
              </li>
              <li>
                {tr(
                  "Wait for identity, balance and models to sync. Then open Playground or create a Gateway key.",
                  "等待账号、额度和模型同步完成，再进入 Playground 或创建 Gateway Key。",
                )}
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
                  fail(
                    tr(
                      "Enter an official Lumina key, not an lg_ gateway key.",
                      "请输入 Lumina 官方 Key，不能使用 lg_ 网关密钥。",
                    ),
                  );
                  return;
                }
                void run("key", key);
              }}
            >
              <label>
                {tr("Official Lumina API Key", "Lumina 官方 API Key")}
                <input
                  name="lumina"
                  type="password"
                  required
                  maxLength={512}
                  autoComplete="off"
                  placeholder={tr(
                    "Paste the official key, not lg_…",
                    "粘贴官方 Key，非 lg_…",
                  )}
                  disabled={pending}
                />
              </label>
              <small>
                {tr(
                  "The gateway verifies your key via the official CLI and stores it encrypted. It will not display the key or submit a generation.",
                  "由本机网关交给官方 CLI 验证，凭证加密存储。不会在页面回显，也不会发起生成。",
                )}
              </small>
              <button className="primary full" disabled={pending}>
                <LockKeyhole />
                {pending
                  ? tr("Connecting…", "正在连接…")
                  : tr("Verify and connect", "验证并绑定")}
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
    if (!confirm(tr("Revoke this key permanently?", "永久撤销此密钥？")))
      return;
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
          tr("API writes · ", "API 写入 · ") +
          (me.api_writes ? tr("Enabled", "已开启") : tr("Disabled", "已关闭")) +
          tr(
            " · Select models, requests per minute and expiry. The full key is shown only once.",
            " · 选择模型、每分钟请求数和有效期，完整密钥只显示一次。",
          )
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
            {tr("Create key", "创建密钥")}
          </Dialog.Trigger>
          <Dialog.Portal>
            <Dialog.Overlay className="shade" />
            <Dialog.Content className="modal">
              <Dialog.Close aria-label={tr("Close", "关闭")} className="close">
                <X />
              </Dialog.Close>
              <Dialog.Title>
                {token
                  ? tr("Save your key", "保存密钥")
                  : tr("Create API key", "创建 API 密钥")}
              </Dialog.Title>
              <Dialog.Description>
                {token
                  ? tr(
                      "The complete key is shown only once.",
                      "完整密钥仅显示一次。",
                    )
                  : tr(
                      "Choose the allowed models and expiration.",
                      "选择可用模型和有效期。",
                    )}
              </Dialog.Description>
              {token ? (
                <>
                  <Code value={token} />
                  <Dialog.Close className="primary">
                    {tr("Done", "完成")}
                  </Dialog.Close>
                </>
              ) : (
                <form onSubmit={create}>
                  <label>
                    {tr("Key name", "密钥名称")}
                    <input
                      name="name"
                      maxLength={60}
                      required
                      placeholder={tr("My integration", "我的应用")}
                    />
                  </label>
                  <div className="inputs">
                    <label>
                      {tr("Requests / min", "每分钟请求数")}
                      <input
                        name="rpm"
                        type="number"
                        defaultValue={60}
                        min={1}
                        max={1200}
                      />
                    </label>
                    <label>
                      {tr("Days", "有效天数")}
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
                  <button className="primary full">
                    {tr("Issue key", "签发密钥")}
                  </button>
                </form>
              )}
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
      </Title>
      {models.data && !models.data.length && (
        <section>
          <Link to="/connection">
            {tr(
              "Connect Lumina and wait for model sync before issuing a key →",
              "请先绑定 Lumina 账号，等待模型同步后再签发密钥 →",
            )}
          </Link>
        </section>
      )}
      <ErrorText text={keys.error || error} />
      <section>
        {!keys.data?.length ? (
          <Empty>{tr("No API keys yet", "暂无 API 密钥")}</Empty>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    tr("Name", "名称"),
                    tr("Prefix", "前缀"),
                    "Models",
                    tr("RPM", "每分钟请求"),
                    tr("Requests", "请求数"),
                    tr("Last used", "上次使用"),
                    tr("Expires", "到期时间"),
                    tr("Status", "状态"),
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
                    <td>{date(tr, k.last_used)}</td>
                    <td>{date(tr, k.expires_at)}</td>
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
                        <button onClick={() => revoke(k.id)}>
                          {tr("Revoke", "撤销")}
                        </button>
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
        sub={tr(
          "Single provider per deployment. Credentials stay on the host.",
          "每个部署使用一个服务提供方，凭证保存在部署主机上。",
        )}
      >
        <button onClick={reload}>
          <RefreshCw />
          {tr("Refresh", "刷新")}
        </button>
      </Title>
      <ErrorText text={error} />
      <div className="work">
        <Health provider={data} />
        {data && (
          <section>
            <h2>{tr("Runtime limits", "运行限制")}</h2>
            {Object.entries({
              version: data.version,
              "active tasks": data.active_limit,
              "submit / second": data.submit_rps,
              "poll / second": data.poll_rps,
              ...data.capabilities,
            }).map(([k, v]) => (
              <div key={k} className="row">
                <span>{pretty(tr, k)}</span>
                <b>{k === "role" ? pretty(tr, String(v)) : String(v)}</b>
              </div>
            ))}
            <Link to="/models">
              {tr("Inspect synced models", "查看已同步模型")} <ArrowRight />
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
        sub={tr(
          "Generation outcomes by key and resolution.",
          "按密钥和分辨率查看生成结果。",
        )}
      >
        <select
          aria-label={tr("Usage range", "统计周期")}
          value={days}
          onChange={(e) => set(e.target.value)}
        >
          {[7, 14, 30].map((n) => (
            <option value={n} key={n}>
              {tr("Last", "最近")} {n} {tr("days", "天")}
            </option>
          ))}
        </select>
      </Title>
      <ErrorText text={u.error} />
      {u.data && (
        <>
          <Chart data={u.data.series} />
          <section>
            <h2>
              {u.data.total} {tr("tasks", "个任务")}
            </h2>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    {[
                      tr("Key", "密钥"),
                      tr("Resolution", "分辨率"),
                      tr("Tasks", "任务"),
                      tr("Success", "成功"),
                      tr("Failed", "失败"),
                      tr("Avg. time", "平均耗时"),
                      tr("Est. credits", "预估额度"),
                      tr("Actual", "实际额度"),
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
            <p>
              {tr(
                "— indicates unavailable usage data.",
                "— 表示暂无用量数据。",
              )}
            </p>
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
        sub={tr(
          "Latest 100 matching audit events.",
          "最近 100 条符合条件的审计记录。",
        )}
      />
      <section>
        <input
          placeholder={tr(
            "Filter action, task ID or request ID",
            "筛选操作、任务 ID 或请求 ID",
          )}
          value={q}
          onChange={(e) => set(e.target.value)}
        />
        <ErrorText text={logs.error} />
        {logs.data?.length ? (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>{tr("Time", "时间")}</th>
                  <th>{tr("Action", "操作")}</th>
                  <th>{tr("Target", "目标")}</th>
                  <th>{tr("Request ID", "请求 ID")}</th>
                </tr>
              </thead>
              <tbody>
                {logs.data.map((l: any, i: number) => (
                  <tr key={i}>
                    <td>{date(tr, l.created_at)}</td>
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
        sub={tr(
          "Manage this workspace and local storage.",
          "管理当前工作区和本地存储。",
        )}
      />
      {me.tenant_id === "local" && <Deployment refresh={refresh} />}
      <div className="work">
        <section>
          <h2>{tr("Tenant policy", "工作区策略")}</h2>
          <form onSubmit={save}>
            <label>
              {tr("Requests per minute", "每分钟请求数")}
              <input
                name="rpm"
                type="number"
                min="30"
                max="1200"
                defaultValue={me.settings.rpm}
              />
            </label>
            <label>
              {tr("Active task limit", "执行中任务上限")}
              <input
                name="active_limit"
                type="number"
                min="1"
                max={live ? 1 : 8}
                defaultValue={me.settings.active_limit}
              />
            </label>
            <label>
              {tr("Media retention (days)", "文件保留天数")}
              <input
                name="retention"
                type="number"
                min="1"
                max="30"
                defaultValue={me.settings.retention}
              />
            </label>
            <p>
              {tr(
                "Expired files are removed automatically. Lowering this value also affects existing files.",
                "过期文件会自动删除。缩短保留期也会影响已有文件。",
              )}
            </p>
            <button className="primary">
              {tr("Save changes", "保存更改")}
            </button>{" "}
            {localMessage(tr, msg)}
          </form>
        </section>
        <section>
          <h2>{tr("Workspace", "工作区")}</h2>
          {Object.entries({
            username: me.username,
            role: me.role,
            tenant: me.tenant_id,
            storage: tr("Private local files", "本地私有文件"),
            "available disk": (p.data?.free_gib ?? "…") + " GiB",
            endpoint: me.base,
          }).map(([k, v]) => (
            <div className="row" key={k}>
              <span>{pretty(tr, k)}</span>
              <b>{k === "role" ? pretty(tr, String(v)) : String(v)}</b>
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
        <h2>{tr("Authentication", "身份验证")}</h2>
        <p>
          {tr(
            "Set LUMINA_KEY in your local environment. Pass the key as a Bearer token. Never embed it in browser code.",
            "在本机环境变量中设置 LUMINA_KEY，以 Bearer 令牌发送。切勿将密钥嵌入浏览器代码。",
          )}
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
        <p>
          {tr(
            "Use Python with httpx or Node.js 22 with ES modules.",
            "使用安装了 httpx 的 Python 或支持 ES 模块的 Node.js 22。",
          )}
        </p>
      </section>
      <CatalogDocs />
      <section>
        <h2>{tr("Video workflow", "视频生成流程")}</h2>
        <p>
          {tr(
            "GET /v1/models returns aliases and options. POST /v1/assets with a multipart file field named file. Use its id in reference_assets for image-to-video.",
            "GET /v1/models 返回别名与选项。用 POST /v1/assets 的 multipart 字段 file 上传文件，图生视频时将返回的 ID 填入 reference_assets。",
          )}
        </p>
        <p>
          {tr(
            "POST /v1/videos/generations returns 202. Reuse the same Idempotency-Key for the same request. Live requests require an approved quote in X-Approval. Poll GET",
            "POST /v1/videos/generations 返回 202。同一请求重试时复用 Idempotency-Key。真实请求需在 X-Approval 中提供已确认的报价凭证。轮询 GET",
          )}{" "}
          {route}/{"{id}"}{" "}
          {tr(
            "and fetch output.url within five minutes.",
            "并在五分钟内获取 output.url。",
          )}
        </p>
        <h3>{tr("Error codes", "错误码")}</h3>
        <p>
          {tr(
            "401 invalid credentials · 403 denied · 409 conflict · 413 oversized request · 422 unsupported input · 429 rate limit (see Retry-After) · 503 dependency unavailable.",
            "401 凭证无效 · 403 拒绝访问 · 409 冲突 · 413 请求过大 · 422 输入不支持 · 429 限流（见 Retry-After） · 503 依赖不可用",
          )}
        </p>
        <p>
          {tr(
            "Never resubmit an unknown submission. Ask an administrator to reconcile it.",
            "提交状态未知时切勿重复提交，请管理员核对。",
          )}
        </p>
      </section>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <LocaleProvider>
      <App />
    </LocaleProvider>
  </BrowserRouter>,
);
