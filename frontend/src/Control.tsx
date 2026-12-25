import { localMessage } from "./messages";
import { useLocale } from "./locale";
import { useState, type FormEvent } from "react";
import { api, useData } from "./api";
import "./control.css";
const path = "/admin/control";
function Models({ user, selected }: { user: any; selected: string[] | null }) {
  const { tr } = useLocale();

  return (
    <div className="policy-models">
      {user.models.map((m: any) => (
        <label key={m.id}>
          <input
            type="checkbox"
            name="models"
            value={m.id}
            defaultChecked={!selected || selected.includes(m.id)}
          />
          {m.name} {!m.enabled && tr(" · Disabled globally", " · 全局停用")}
        </label>
      ))}
    </div>
  );
}
export default function Control({ refresh }: { refresh: () => void }) {
  const { tr } = useLocale();

  const view = useData(path, 6000);
  const [id, select] = useState(""),
    [message, notify] = useState<string | [string, string]>(""),
    [busy, wait] = useState(false);
  const data = view.data;
  if (!data || view.error)
    return (
      <section>
        {localMessage(tr, view.error) ||
          tr("Loading permissions…", "正在读取权限…")}
      </section>
    );
  const u = data.users.find((v: any) => v.id === id) || data.users[0],
    g = data.gate;
  const url = "/users/" + u.id;
  async function save(route: string, body: object) {
    wait(true);
    notify(["Saving…", "正在保存…"]);
    try {
      await api(path + route, "PATCH", body);
      view.reload();
      refresh();
      notify(["Changes saved and audited.", "变更已保存并记入审计日志。"]);
    } catch (e) {
      notify((e as Error).message);
      view.reload();
    } finally {
      wait(false);
    }
  }
  function switchGate() {
    if (
      !confirm(
        g.enabled
          ? tr(
              "Unsent queued jobs will fail and old quotes will expire. Accepted jobs continue. Disable writes?",
              "关闭后未提交的排队任务会失败，旧报价作废。上游已有任务继续处理。确认关闭？",
            )
          : tr(
              "Authorized users will be able to upload, estimate and confirm submissions. Enable writes?",
              "开启后将允许有权限的用户上传、估价和确认提交。确认开启？",
            ),
      )
    )
      return;
    save("/gate", { enabled: !g.enabled, epoch: g.epoch });
  }
  function submit(e: FormEvent<HTMLFormElement>, k?: any) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const val = (n: string) => (f.get(n) === "" ? null : Number(f.get(n)));
    const models = f.getAll("models");
    if (k) {
      if (!models.length) {
        notify([
          "Select at least one model for this key.",
          "请为 Key 选择至少一个模型。",
        ]);
        return;
      }
      save(url + "/keys/" + k.id, {
        models,
        enabled: f.has("enabled"),
        rpm: val("rpm"),
        days: val("days"),
        policy_version: k.policy_version,
      });
    } else {
      save(url, {
        enabled: u.role === "admin" || f.has("enabled"),
        generate: f.has("generate"),
        api: f.has("api"),
        playground: f.has("playground"),
        allowed_models: f.has("all") ? null : models,
        daily: val("daily"),
        monthly: val("monthly"),
        concurrency: val("concurrency"),
        policy_version: u.policy_version,
      });
    }
  }
  return (
    <div className="policies">
      <h1>{tr("Write access", "写入与权限")}</h1>
      <section>
        <div className="gate-head">
          <div>
            <h2>
              {data.mode === "mock" ? "Mock" : "Live"}{" "}
              {tr("write gate", "写入总开关")}
            </h2>
            <strong className={g.enabled ? "on" : "off"}>
              {g.enabled
                ? tr("Enabled", "已开启")
                : tr("Disabled · Read only", "已关闭 · 只读")}
            </strong>{" "}
            {tr("· Revision", "· 版本")} {g.epoch} ·{" "}
            {new Date(g.changed_at).toLocaleString(tr("en", "zh-CN"))}
          </div>
          <button
            className={g.enabled ? "" : "primary"}
            disabled={busy}
            onClick={switchGate}
          >
            {g.enabled
              ? tr("Disable writes", "关闭写入")
              : tr("Enable writes", "开启写入")}
          </button>
        </div>
        <p>
          {tr(
            "Disabling writes invalidates quotes and stops unsent queued jobs. Sent operations cannot be recalled. Queries and downloads remain available. Each Live generation still needs an estimate and separate approval.",
            "关闭会作废报价并终止未提交的排队任务。已发出的操作无法撤回，查询和下载继续可用。Live 每次生成仍需估价并单独确认。",
          )}
        </p>
      </section>
      <div role="status">
        {Array.isArray(message) ? tr(...message) : localMessage(tr, message)}
      </div>
      <section>
        <label>
          {tr("Manage user", "管理用户")}
          <select
            value={u.id}
            onChange={(e) => {
              select(e.target.value);
              notify("");
            }}
          >
            {data.users.map((v: any) => (
              <option key={v.id} value={v.id}>
                {v.username} ·{" "}
                {v.role === "admin"
                  ? tr("Administrator", "管理员")
                  : tr("Member", "成员")}{" "}
                {!v.enabled && tr(" · Disabled", " · 已停用")}
              </option>
            ))}
          </select>
        </label>
        <div className="policy-stats">
          {[
            [tr("Today / limit", "今日已用 / 上限"), u.usage.today, u.daily],
            [
              tr("This month / limit", "本月已用 / 上限"),
              u.usage.month,
              u.monthly,
            ],
            [
              tr("Running / effective concurrency", "执行中 / 有效并发"),
              u.usage.active,
              Math.min(data.capacity, u.tenant_limit, u.concurrency),
            ],
          ].map(([title, count, max]) => (
            <div key={title}>
              {title}
              <h2>
                {count} / {max ?? tr("Unlimited", "不限")}
              </h2>
            </div>
          ))}
        </div>
        <p>
          {tr("UTC calendar days and months. ", "UTC 自然日与自然月。")}
          {data.mode === "mock"
            ? tr(
                "Each mock task counts as one unit. ",
                "模拟任务每次计 1 单位。",
              )
            : tr(
                "Credits are reserved for queued jobs. Estimates apply until actual costs are known. ",
                "按 credits 预留，包含排队任务，未取得实际费用时使用估值。",
              )}
          {tr(
            "The lowest system, workspace or user concurrency cap applies.",
            "并发取系统、工作区、用户上限中的最小值。",
          )}
        </p>
        <form key={u.id + ":" + u.policy_version} onSubmit={(e) => submit(e)}>
          <div className="policy-options">
            {[
              [
                "enabled",
                tr("Allow sign-in and key access", "允许登录及使用 Key"),
              ],
              ["generate", tr("Generation permission", "生成授权")],
              ["playground", tr("Playground writes", "Playground 写入")],
              ["api", tr("API writes", "API 写入")],
            ].map(([name, label]) => (
              <label key={name}>
                <input
                  name={name}
                  type="checkbox"
                  disabled={name === "enabled" && u.role === "admin"}
                  defaultChecked={u[name]}
                />
                {label}
              </label>
            ))}
          </div>
          <div className="policy-inputs">
            {[
              ["daily", tr("Daily budget", "日额度")],
              ["monthly", tr("Monthly budget", "月额度")],
              ["concurrency", tr("Maximum concurrency", "最大并发")],
            ].map(([key, label]) => (
              <label key={key}>
                {label}
                <input
                  type="number"
                  name={key}
                  min={key === "concurrency" ? 1 : 0}
                  max={key === "concurrency" ? 8 : 1e9}
                  required={key === "concurrency"}
                  placeholder={tr("Blank for unlimited", "留空不限")}
                  defaultValue={u[key] ?? ""}
                />
              </label>
            ))}
          </div>
          <h3>{tr("User model access", "用户模型范围")}</h3>
          <label className="allow-all">
            <input
              name="all"
              type="checkbox"
              defaultChecked={u.allowed_models === null}
            />
            {tr(
              "Allow all available models, including future additions",
              "允许所有可用模型，含以后同步的模型",
            )}
          </label>
          <Models user={u} selected={u.allowed_models} />
          <button disabled={busy} className="primary">
            {tr("Save user permissions", "保存用户权限")}
          </button>
        </form>
      </section>
      <section key={u.id}>
        <h2>{tr("Gateway API Keys", "Gateway API 密钥")}</h2>
        <p>
          {tr(
            "Access is the intersection of user grants, available models and key scope. Leave expiry blank to keep the current date.",
            "权限取用户、可用模型和 Key 白名单的交集。留空有效期将保留原到期时间。",
          )}
        </p>
        {!u.keys.length && (
          <p>{tr("This user has no keys.", "该用户暂无密钥。")}</p>
        )}
        {u.keys.map((k: any) => (
          <details key={k.id + ":" + k.policy_version}>
            <summary>
              {k.name} ·{" "}
              {k.revoked
                ? tr("Revoked", "已撤销")
                : !k.enabled
                  ? tr("Disabled", "已停用")
                  : Date.parse(k.expires_at) <= Date.now()
                    ? tr("Expired", "已过期")
                    : tr("Enabled", "已启用")}{" "}
              · {k.requests} {tr("requests ·", "次请求 ·")}{" "}
              {new Date(k.expires_at).toLocaleString(tr("en", "zh-CN"))}{" "}
              {tr("Expires", "到期")}
            </summary>
            {!k.revoked && (
              <form onSubmit={(e) => submit(e, k)}>
                <div className="policy-inputs">
                  <label>
                    {tr("Enable", "启用")}
                    <input
                      type="checkbox"
                      name="enabled"
                      defaultChecked={k.enabled}
                    />
                  </label>
                  <label>
                    {tr("Requests per minute", "每分钟请求")}
                    <input
                      name="rpm"
                      type="number"
                      required
                      min={1}
                      max={1200}
                      defaultValue={k.rpm}
                    />
                  </label>
                  <label>
                    {tr("Valid days from now", "从现在起有效天数")}
                    <input
                      type="number"
                      min={1}
                      max={365}
                      name="days"
                      placeholder={tr("Keep unchanged", "保持不变")}
                    />
                  </label>
                </div>
                <Models user={u} selected={k.models} />
                <button disabled={busy}>
                  {tr("Save key permissions", "保存 Key 权限")}
                </button>
              </form>
            )}
          </details>
        ))}
      </section>
    </div>
  );
}
