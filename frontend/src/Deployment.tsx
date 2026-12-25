import { localMessage } from "./messages";
import { useLocale } from "./locale";
import { useState, type FormEvent } from "react";
import { api, useData } from "./api";

export function SyncClock({ state }: { state: any }) {
  const { tr } = useLocale();

  const format = (s?: string) =>
    s ? new Date(s).toLocaleString(tr("en", "zh-CN")) : tr("None yet", "暂无");
  return (
    <p>
      {tr("Sync status", "同步状态")}　
      {state?.status
        ? tr(
            state.status,
            (
              {
                running: "同步中",
                idle: "空闲",
                ready: "就绪",
                failed: "失败",
                succeeded: "成功",
                scheduled: "已安排",
                requested: "已请求",
                retry: "等待重试",
              } as Record<string, string>
            )[state.status] || state.status,
          )
        : "…"}
      <br />
      {tr("Last success", "上次成功")}　{format(state?.last_success)}
      <br />
      {state?.failure
        ? tr("Retry after failure", "失败重试")
        : tr("Next sync", "下次同步")}
      　{format(state?.next_at)}
      {state?.failure && (
        <>
          <br />
          {tr("Last attempt", "最近尝试")}　{format(state.last_attempt)} ·{" "}
          {state.failure}
        </>
      )}
    </p>
  );
}
export function Deployment({ refresh }: { refresh: () => void }) {
  const { tr } = useLocale();

  const view = useData("/admin/deployment", 15000),
    clock = useData("/admin/sync", 4000);
  const [msg, set] = useState<string | [string, string]>(""),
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
        set([
          "Settings applied. Existing links keep their original expiry.",
          "设置已生效。已有下载链接按原有效期过期。",
        ]);
        refresh();
        view.reload();
      } else {
        await api("/admin/sync", "POST");
        set(["Sync requested.", "已请求同步。"]);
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
      <h2>{tr("Deployment and model sync", "部署地址与模型同步")}</h2>
      {d && (
        <form key={d.version} onSubmit={save}>
          <label>
            {tr("API Base URL", "API 基础地址")}
            <select name="api_url" defaultValue={d.api_url}>
              {d.allowed.map((s: string) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <small>
            {tr(
              "Choose a trusted deployment address. Docs, examples and new signed links use this address. The console connection is configured separately.",
              "仅可选部署配置中已信任的地址。修改后，文档、调用示例和新签名链接均使用新地址。控制台连接地址由部署端独立配置。",
            )}
          </small>
          <label>
            {tr("Model sync interval (seconds)", "模型同步周期（秒）")}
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
            {tr(
              "Applies to all connected workspaces. Choose 60 seconds to 7 days. Failures retry after 5 minutes.",
              "适用于所有已绑定工作区。允许 60 秒至 7 天，失败 5 分钟后重试。",
            )}
          </small>
          <button className="primary" disabled={busy}>
            {tr("Save deployment settings", "保存部署设置")}
          </button>
        </form>
      )}
      <h3>{tr("Current workspace", "当前工作区")}</h3>
      <SyncClock state={clock.data} />
      <button
        disabled={busy || clock.data?.status === "running"}
        onClick={() => save()}
      >
        {tr("Sync now", "立即同步")}
      </button>
      <p role="status">
        {localMessage(
          tr,
          view.error || clock.error || (Array.isArray(msg) ? tr(...msg) : msg),
        )}
      </p>
    </section>
  );
}
