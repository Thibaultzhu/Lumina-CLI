import { useState, type FormEvent } from "react";
import { api, useData } from "./api";

export function SyncClock({ state }: { state: any }) {
  const format = (s?: string) => (s ? new Date(s).toLocaleString() : "暂无");
  return (
    <p>
      同步状态　{state?.status || "…"}
      <br />
      上次成功　{format(state?.last_success)}
      <br />
      {state?.failure ? "失败重试" : "下次同步"}　{format(state?.next_at)}
      {state?.failure && (
        <>
          <br />
          最近尝试　{format(state.last_attempt)} · {state.failure}
        </>
      )}
    </p>
  );
}
export function Deployment({ refresh }: { refresh: () => void }) {
  const view = useData("/admin/deployment", 15000),
    clock = useData("/admin/sync", 4000);
  const [msg, set] = useState(""),
    [busy, wait] = useState(false);
  const d = view.data;
  async function save(e?: FormEvent<HTMLFormElement>) {
    e?.preventDefault();
    wait(true);
    set("");
    try {
      if (e) {
        const form = new FormData(e.currentTarget);
        await api("/admin/deployment", "PATCH", {
          api_url: form.get("api_url"),
          sync_seconds: Number(form.get("sync_seconds")),
          version: d.version,
        });
        set("设置已生效。已有下载链接按原有效期过期。");
        refresh();
        view.reload();
      } else {
        await api("/admin/sync", "POST");
        set("已请求同步。");
      }
      clock.reload();
    } catch (e) {
      set((e as Error).message);
      view.reload();
    } finally {
      wait(false);
    }
  }
  return (
    <section>
      <h2>部署地址与模型同步</h2>
      {d && (
        <form key={d.version} onSubmit={save}>
          <label>
            API Base URL
            <select name="api_url" defaultValue={d.api_url}>
              {d.allowed.map((s: string) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <small>
            仅可选部署配置中已信任的地址。修改后，文档、调用示例和新签名链接均使用新地址。控制台连接地址由部署端独立配置。
          </small>
          <label>
            模型同步周期（秒）
            <input
              type="number"
              required
              name="sync_seconds"
              min={60}
              max={604800}
              defaultValue={d.sync_seconds}
            />
          </label>
          <small>
            适用于所有已绑定工作区。允许 60 秒至 7 天，失败 5 分钟后重试。
          </small>
          <button className="primary" disabled={busy}>
            保存部署设置
          </button>
        </form>
      )}
      <h3>当前工作区</h3>
      <SyncClock state={clock.data} />
      <button
        disabled={busy || clock.data?.status === "running"}
        onClick={() => save()}
      >
        立即同步
      </button>
      <p role="status">{view.error || clock.error || msg}</p>
    </section>
  );
}
