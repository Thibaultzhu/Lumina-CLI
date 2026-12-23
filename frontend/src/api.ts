import { useState, useEffect } from "react";
const prefix = (
  (window as Window & { LUMINA_API?: string }).LUMINA_API || ""
).replace(/\/$/, "");
export let csrf = "";
export function session(value: string) {
  csrf = value;
}
export async function api(
  path: string,
  method = "GET",
  body?: unknown,
  extra: Record<string, string> = {},
) {
  const file = body instanceof FormData;
  const res = await fetch(prefix + path, {
    credentials: "include",
    redirect: "error",
    method,
    headers: {
      ...(body && !file ? { "Content-Type": "application/json" } : {}),
      "X-CSRF": csrf,
      ...extra,
    },
    body: file ? body : JSON.stringify(body),
  });
  const obj = await res.json();
  if (!res.ok) throw new Error(obj.error?.message || "Request failed");
  return obj;
}
export function useData(path: string, period = 0) {
  const [data, set] = useState<any>(),
    [error, fail] = useState(""),
    [version, bump] = useState(0);
  useEffect(() => {
    if (!path) return;
    let stopped = false;
    const read = async () => {
      try {
        const v = await api(path);
        if (!stopped) {
          set(v);
          fail("");
        }
      } catch (e) {
        if (!stopped) fail((e as Error).message);
      }
    };
    read();
    const id = period ? setInterval(read, period) : undefined;
    return () => {
      stopped = true;
      clearInterval(id);
    };
  }, [path, period, version]);
  return { data, error, reload: () => bump((n) => n + 1) };
}
export const route = "/v1/generations";
export type Task = {
  id: string;
  status: string;
  model: string;
  mode: string;
  created_at: string;
  request_id: string;
  error?: { message: string };
  output?: { url: string; expires: number };
  events: { status: string; created_at: string; reason: string }[];
  request_payload: {
    mode: string;
    resolution: string;
    aspect_ratio: string;
    duration?: number;
    frames?: number;
  };
};
export type Model = {
  id: string;
  name: string;
  enabled: boolean;
  version: string;
  synced_at: string;
  schema: {
    default_mode?: string;
    media: string;
    endpoint: string;
    branches: Record<string, any>;
    options: Record<string, (string | number)[]>;
    max_prompt: number;
    scenarios: string[];
  };
};
