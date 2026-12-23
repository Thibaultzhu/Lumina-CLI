import { useState, type FormEvent } from "react";
import { api, useData } from "./api";
import "./control.css";
const path = "/admin/control";
function Models({ user, selected }: { user: any; selected: string[] | null }) {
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
          {m.name} {!m.enabled && " · 全局停用"}
        </label>
      ))}
    </div>
  );
}
export default function Control({ refresh }: { refresh: () => void }) {
  const view = useData(path, 6000);
  const [id, select] = useState(""),
    [message, notify] = useState(""),
    [busy, wait] = useState(false);
  const data = view.data;
  if (!data || view.error)
    return <section>{view.error || "正在读取权限…"}</section>;
  const u = data.users.find((v: any) => v.id === id) || data.users[0],
    g = data.gate;
  const url = "/users/" + u.id;
  async function save(route: string, body: object) {
    wait(true);
    notify("正在保存…");
    try {
      await api(path + route, "PATCH", body);
      view.reload();
      refresh();
      notify("变更已保存并记入审计日志。");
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
          ? "关闭后未提交的排队任务会失败，旧报价作废。上游已有任务继续处理。确认关闭？"
          : "开启后将允许有权限的用户上传、估价和确认提交。确认开启？",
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
        notify("请为 Key 选择至少一个模型。");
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
      <h1>写入与权限</h1>
      <section>
        <div className="gate-head">
          <div>
            <h2>{data.mode === "mock" ? "Mock" : "Live"} 写入总开关</h2>
            <strong className={g.enabled ? "on" : "off"}>
              {g.enabled ? "已开启" : "已关闭 · 只读"}
            </strong>{" "}
            · 版本 {g.epoch} · {new Date(g.changed_at).toLocaleString()}
          </div>
          <button
            className={g.enabled ? "" : "primary"}
            disabled={busy}
            onClick={switchGate}
          >
            {g.enabled ? "关闭写入" : "开启写入"}
          </button>
        </div>
        <p>
          关闭会作废报价并终止未提交的排队任务。已发出的操作无法撤回，查询和下载继续可用。Live
          每次生成仍需估价并单独确认。
        </p>
      </section>
      <div role="status">{message}</div>
      <section>
        <label>
          管理用户
          <select
            value={u.id}
            onChange={(e) => {
              select(e.target.value);
              notify("");
            }}
          >
            {data.users.map((v: any) => (
              <option key={v.id} value={v.id}>
                {v.username} · {v.role} {!v.enabled && " · 已停用"}
              </option>
            ))}
          </select>
        </label>
        <div className="policy-stats">
          {[
            ["今日已用 / 上限", u.usage.today, u.daily],
            ["本月已用 / 上限", u.usage.month, u.monthly],
            [
              "执行中 / 有效并发",
              u.usage.active,
              Math.min(data.capacity, u.tenant_limit, u.concurrency),
            ],
          ].map(([title, count, max]) => (
            <div key={title}>
              {title}
              <h2>
                {count} / {max ?? "不限"}
              </h2>
            </div>
          ))}
        </div>
        <p>
          UTC 自然日与自然月。
          {data.mode === "mock"
            ? "模拟任务每次计 1 单位。"
            : "按 credits 预留，包含排队任务，未取得实际费用时使用估值。"}
          并发取系统、工作区、用户上限中的最小值。
        </p>
        <form key={u.id + ":" + u.policy_version} onSubmit={(e) => submit(e)}>
          <div className="policy-options">
            {[
              ["enabled", "允许登录及使用 Key"],
              ["generate", "生成授权"],
              ["playground", "Playground 写入"],
              ["api", "API 写入"],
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
              ["daily", "日额度"],
              ["monthly", "月额度"],
              ["concurrency", "最大并发"],
            ].map(([key, label]) => (
              <label key={key}>
                {label}
                <input
                  type="number"
                  name={key}
                  min={key === "concurrency" ? 1 : 0}
                  max={key === "concurrency" ? 8 : 1e9}
                  required={key === "concurrency"}
                  placeholder="留空不限"
                  defaultValue={u[key] ?? ""}
                />
              </label>
            ))}
          </div>
          <h3>用户模型范围</h3>
          <label className="allow-all">
            <input
              name="all"
              type="checkbox"
              defaultChecked={u.allowed_models === null}
            />
            允许所有可用模型，含以后同步的模型
          </label>
          <Models user={u} selected={u.allowed_models} />
          <button disabled={busy} className="primary">
            保存用户权限
          </button>
        </form>
      </section>
      <section key={u.id}>
        <h2>Gateway API Keys</h2>
        <p>
          权限取用户、可用模型和 Key 白名单的交集。留空有效期将保留原到期时间。
        </p>
        {!u.keys.length && <p>该用户暂无密钥。</p>}
        {u.keys.map((k: any) => (
          <details key={k.id + ":" + k.policy_version}>
            <summary>
              {k.name} ·{" "}
              {k.revoked
                ? "已撤销"
                : !k.enabled
                  ? "已停用"
                  : Date.parse(k.expires_at) <= Date.now()
                    ? "已过期"
                    : "已启用"}{" "}
              · {k.requests} 次请求 · {new Date(k.expires_at).toLocaleString()}{" "}
              到期
            </summary>
            {!k.revoked && (
              <form onSubmit={(e) => submit(e, k)}>
                <div className="policy-inputs">
                  <label>
                    启用
                    <input
                      type="checkbox"
                      name="enabled"
                      defaultChecked={k.enabled}
                    />
                  </label>
                  <label>
                    每分钟请求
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
                    从现在起有效天数
                    <input
                      type="number"
                      min={1}
                      max={365}
                      name="days"
                      placeholder="保持不变"
                    />
                  </label>
                </div>
                <Models user={u} selected={k.models} />
                <button disabled={busy}>保存 Key 权限</button>
              </form>
            )}
          </details>
        ))}
      </section>
    </div>
  );
}
