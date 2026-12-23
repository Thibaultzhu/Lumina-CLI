import { useState, type ComponentType } from "react";
import type { Model } from "./api";
import "./schema.css";

const descriptions: Record<string, string> = {
  prompt: "提示词，描述希望生成的内容",
  negative_prompt: "描述希望避免的内容",
  text: "待合成的文本",
  resolution: "输出分辨率",
  aspect_ratio: "画面宽高比",
  frames: "输出视频的总帧数",
  duration: "视频时长（秒）",
  with_audio: "是否生成音频",
  seed: "生成使用的随机种子",
  prompt_extend: "是否扩写提示词",
  mm: "参考素材，填写当前工作区的素材 ID",
  img: "参考图片的素材 ID",
  reference_assets: "参考图片的素材 ID",
  camera_fixed: "是否固定镜头",
  camerafixed: "是否固定镜头",
  creative_rephraser: "控制提示词的创意扩写",
  draft: "是否生成草稿",
  draft_parent: "已查看的草稿任务 ID",
  last_prompt_pic: "尾帧图片的素材 ID",
  first_prompt_pic: "首帧图片的素材 ID",
  quality: "输出质量",
  image_size: "图片尺寸档位",
  width: "图片宽度",
  height: "图片高度",
  force_single: "是否仅生成一张图片",
  image_offset_end: "本次生成的图片数量上限",
  count: "生成图片数量",
  optimize_prompt_options_mode: "提示词优化方式",
  pitch: "音调",
  volume: "音量",
  format: "音频格式",
  language: "语音语言，受所选音色限制",
  voice_id: "合成语音使用的音色",
  sample_rate: "音频采样率",
  speed_ratio: "语速调节",
  "X-Api-Resource-Id": "语音服务资源标识",
  size: "输出图片尺寸或像素面积",
  max_ratio: "宽高比上限",
  min_ratio: "宽高比下限",
  background: "背景类型，透明背景须使用 PNG",
  output_format: "图片输出格式",
  cot_mode: "推理模式",
  close_search: "是否关闭搜索",
  allow_llm_fallback: "扩写失败时是否使用原提示词",
  use_pre_llm: "是否用语言模型改写提示词",
  model_version: "上游模型版本",
  guidance_scale: "文本对画面的引导强度",
  pre_llm_result: "自定义提示词扩写结果",
  pre_vlm_version: "视觉意图模型版本",
  cfg_rescale_factor: "调整去噪分布的缩放因子",
  multi_max_cfg_time: "多图编辑引导时间上限",
  multi_min_cfg_time: "多图编辑引导时间下限",
  single_max_cfg_time: "单图编辑引导时间上限",
  single_min_cfg_time: "单图编辑引导时间下限",
  multi_edit_guidance_weight: "多图编辑的文本引导权重",
  single_edit_guidance_weight: "单图编辑的文本引导权重",
  multi_edit_guidance_weight_image: "多图编辑的原图引导权重",
  single_edit_guidance_weight_image: "单图编辑的原图引导权重",
  scale: "文本描述的影响强度",
  llm_seed: "提示词扩写的随机种子",
  i2i_strength: "图生图强度，较低值更接近原图",
  req_schedule_conf: "美学增强配置",
  ddim_steps: "推理采样步数",
  final_linear_steps: "低噪区域推理步数，应小于总采样步数",
};
const modes: Record<string, string> = {
  x2v: "多模态生视频",
  "x2v-text": "文生视频",
  "x2v-image": "图生视频",
  i2v: "图生视频",
  flf: "首尾帧生视频",
  "flf-first_last_frame": "首尾帧生视频",
  motion: "动作驱动",
  t2i: "文生图",
  i2i: "图生图",
  t2a: "文本生成音频",
  ta2a: "文本与音频输入",
  edit: "视频编辑",
  "edit-video": "视频编辑",
  ev: "视频续写",
  "ev-video": "视频续写",
  t2i2v: "文本经图片生成视频",
  "text-to-video": "文生视频",
  "image-to-video": "图生视频",
};
function modeTitle(id: string) {
  const base = id.replace(/-(draft|final)$/, "");
  return modes[base]
    ? modes[base] +
        (id.endsWith("-draft")
          ? " · 草稿"
          : id.endsWith("-final")
            ? " · 定稿"
            : "") +
        " / " +
        id
    : id;
}
type Value = string | number | boolean;
type Field = {
  type: string;
  enum?: Value[];
  default?: Value;
  description?: string;
  minimum?: number;
  maximum?: number;
  step?: number;
  minLength?: number;
  maxLength?: number;
  asset?: boolean;
  accept?: string[];
  sizes?: string[];
  dimensions?: {
    min_dimension: number;
    max_dimension: number;
    size_modes: string[];
    rules?: Record<string, number>;
  };
  voices?: Record<string, { name: string; languages: string[] }>;
};
type Branch = {
  fields: Record<string, Field>;
  required: string[];
  fixed: Record<string, Value>;
  example: Record<string, Value>;
  reason?: string;
  workflow?: { reason: string };
  billing?: string;
  type: string;
};
type Props = {
  m: Model;
  base: string;
  live: boolean;
  Code: ComponentType<{ value: string }>;
};
const tabs = ["Parameters", "Request Example", "Raw Schema"];
function legacyBranch(m: Model, mode: string): Branch {
  const fields: Record<string, Field> = {
    prompt: { type: "string", maxLength: m.schema.max_prompt },
  };
  const example: Record<string, Value> = { prompt: "一只纸船漂过清晨的湖面。" };
  for (const [key, options] of Object.entries(m.schema.options)) {
    if (key === "mode") continue;
    fields[key] = { type: typeof options[0], enum: options };
    example[key] = options[0];
  }
  if (mode === "image-to-video")
    fields.reference_assets = { asset: true, accept: ["img"], type: "array" };
  return {
    fields,
    example,
    required: Object.keys(fields),
    fixed: {},
    type: mode,
  };
}
function initial(b: Branch) {
  return Object.fromEntries(
    Object.entries(b.example).filter(
      ([key]) =>
        !(key in b.fixed) &&
        !b.fields[key]?.asset &&
        !["draft_parent", "voice_id"].includes(key),
    ),
  );
}
function show(x: Value | undefined) {
  return x === undefined ? "未声明" : x === "" ? '""（自动）' : String(x);
}
function choicesFor(f: Field) {
  return f.enum ?? (f.type === "boolean" ? [true, false] : undefined);
}
function limits(f: Field) {
  const choices = choicesFor(f);
  const d = f.dimensions;
  if (f.asset)
    return (
      (f.accept ?? [])
        .map((x) => ({ img: "图片", video: "视频", audio: "音频" })[x] ?? x)
        .join(" / ") +
      (f.type === "array" ? " · 多个 ID 用逗号分隔" : " · 单个 ID")
    );
  const info = [
    choices
      ? choices.length > 8
        ? "共 " + choices.length + " 项，见下拉菜单"
        : choices.map(show).join(" / ")
      : null,
    f.sizes?.join(" / "),
    d?.size_modes.includes("dimensions")
      ? "宽x高，每边 " + d.min_dimension + "–" + d.max_dimension + " px"
      : null,
    d?.rules?.dimension_multiple_of
      ? "边长为 " + d.rules.dimension_multiple_of + " 的倍数"
      : null,
    d?.rules?.min_total_pixels
      ? "最少 " + d.rules.min_total_pixels + " 像素"
      : null,
    d?.rules?.max_total_pixels
      ? "最多 " + d.rules.max_total_pixels + " 像素"
      : null,
    f.minimum != null ? "≥ " + f.minimum : null,
    f.maximum != null ? "≤ " + f.maximum : null,
    f.step ? "步长 " + f.step : null,
    f.minLength ? "至少 " + f.minLength + " 字符" : null,
    f.maxLength ? "最多 " + f.maxLength + " 字符" : null,
  ].filter(Boolean);
  return (
    info.join(" · ") ||
    ({ string: "自由文本", integer: "整数", number: "数值" }[f.type] ?? f.type)
  );
}
const assetIds = (v: Value) =>
  String(v)
    .split(/[,，\s]+/)
    .filter(Boolean);
function curlExample(
  url: string,
  json: string,
  generate: boolean,
  live: boolean,
) {
  const lines = [
    "curl --fail-with-body -sS -X POST " + JSON.stringify(url),
    '-H "Authorization: Bearer ${LUMINA_KEY:?请先设置 Gateway Key}"',
    '-H "Content-Type: application/json"',
  ];
  if (generate) {
    lines.push('-H "Idempotency-Key: ${IDEMPOTENCY_KEY:?请设置唯一请求标识}"');
    if (live)
      lines.push(
        '-H "X-Approval: ${APPROVAL:?请先获取本次请求的一次性审批凭证}"',
      );
  }
  lines.push("--data-binary '" + json.replaceAll("'", "'\\''") + "'");
  return lines.join(" \\\n  ");
}
export function codeExample(
  format: string,
  url: string,
  json: string,
  generate: boolean,
  live: boolean,
) {
  if (format === "JSON") return json;
  const target = JSON.stringify(url);
  const body = JSON.stringify(json);
  if (format.endsWith("Python"))
    return [
      "import json, os, httpx",
      'headers = {"Authorization": "Bearer " + os.environ["LUMINA_KEY"]}',
      ...(generate
        ? ['headers["Idempotency-Key"] = os.environ["IDEMPOTENCY_KEY"]']
        : []),
      ...(generate && live
        ? ['headers["X-Approval"] = os.environ["APPROVAL"]']
        : []),
      "body = json.loads(" + body + ")",
      "r = httpx.post(" + target + ", json=body, headers=headers, timeout=90)",
      "r.raise_for_status()",
      "print(r.json())",
    ].join("\n");
  if (format.endsWith("Node.js"))
    return [
      'const headers = {"Content-Type":"application/json",Authorization:"Bearer "+process.env.LUMINA_KEY};',
      ...(generate
        ? ['headers["Idempotency-Key"] = process.env.IDEMPOTENCY_KEY;']
        : []),
      ...(generate && live
        ? ['headers["X-Approval"] = process.env.APPROVAL;']
        : []),
      "fetch(" +
        target +
        ',{method:"POST",headers,redirect:"error",body:' +
        body +
        "})",
      "  .then(async r => console.log(r.status, await r.json()));",
    ].join("\n");
  return curlExample(url, json, generate, live);
}
export function SchemaExplorer(props: Props) {
  const { m } = props;
  const [loaded, load] = useState(false);
  const [tab, setTab] = useState(tabs[0]);
  const branches = Object.keys(m.schema.branches);
  const legacy = !branches.length;
  const options = legacy ? (m.schema.options.mode || []).map(String) : branches;
  const [mode, setMode] = useState(m.schema.default_mode || options[0]);
  return (
    <details
      className="schema-box"
      onToggle={(e) => {
        if (e.currentTarget.open) load(true);
      }}
    >
      <summary>View schema</summary>
      {loaded && (
        <>
          <div className="schema-nav">
            <div role="group" aria-label="Schema 视图">
              {tabs.map((t) => (
                <button
                  key={t}
                  aria-pressed={tab === t}
                  onClick={() => setTab(t)}
                >
                  {t}
                </button>
              ))}
            </div>
            {tab !== tabs[2] && (
              <label>
                模式
                <select
                  aria-label="生成模式"
                  value={mode}
                  onChange={(e) => setMode(e.target.value)}
                >
                  {options.map((o) => (
                    <option key={o} value={o}>
                      {modeTitle(o)}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <ModePanel
            key={mode}
            {...props}
            mode={mode}
            tab={tab}
            legacy={legacy}
            onExample={() => setTab(tabs[1])}
          />
        </>
      )}
    </details>
  );
}
function ModePanel({
  m,
  mode,
  tab,
  legacy,
  base,
  live,
  Code,
  onExample,
}: Props & {
  onExample: () => void;
  mode: string;
  tab: string;
  legacy: boolean;
}) {
  const b: Branch = legacy ? legacyBranch(m, mode) : m.schema.branches[mode];
  const [values, update] = useState<Record<string, Value | undefined>>(() =>
    initial(b),
  );
  const [format, setFormat] = useState("校验 cURL");
  if (tab === tabs[2])
    return <Code value={JSON.stringify(m.schema, null, 2)} />;
  const fields = b.fields;
  const params: Record<string, Value | string[]> = {};
  const issues: string[] = [];
  function change(key: string, x?: Value) {
    update({
      ...values,
      [key]: x,
      ...(key === "voice_id" && fields.language
        ? { language: fields.language.enum?.includes("") ? "" : undefined }
        : {}),
    });
  }
  const langs = fields.voice_id?.voices?.[String(values.voice_id)]?.languages;
  const inputs = Object.keys(fields)
    .sort(
      (a, c) => Number(b.required.includes(c)) - Number(b.required.includes(a)),
    )
    .map((k) => {
      const f = fields[k],
        v = values[k],
        required = b.required.includes(k),
        fixed = k in b.fixed;
      const choices = choicesFor(f);
      const number = ["integer", "number"].includes(f.type);
      const multi = f.type === "array";
      const isText = ["prompt", "negative_prompt", "text"].includes(k);
      let problem = "";
      if (!fixed) {
        if (
          v === undefined ||
          (typeof v === "string" && !v.trim() && v !== "")
        ) {
          if (required) problem = "请填写";
        } else {
          const x = multi
            ? assetIds(v)
            : number
              ? Number(v)
              : f.asset
                ? String(v).trim()
                : v;
          params[k] = x;
          if (required && v === "") problem = "请填写";
          if (
            number &&
            (!Number.isFinite(Number(x)) ||
              Number(x) < (f.minimum ?? -Infinity) ||
              Number(x) > (f.maximum ?? Infinity) ||
              (f.type === "integer" && !Number.isInteger(Number(x))))
          )
            problem = "请检查数值范围";
          if (
            f.asset &&
            (!assetIds(v).length ||
              assetIds(v).some((id) => !/^ast_[\w-]+$/.test(id)) ||
              (!multi && assetIds(v).length !== 1))
          )
            problem = "请输入 ast_ 开头的素材 ID";
          if (k === "draft_parent" && !/^vid_[\w-]+$/.test(String(v)))
            problem = "请填写草稿任务 ID";
          if (number && f.step) {
            const steps = (Number(x) - (f.minimum ?? 0)) / f.step;
            if (Math.abs(steps - Math.round(steps)) > 1e-7)
              problem = "请按步长填写";
          }
          if (f.sizes && !f.sizes.includes(String(v))) {
            const d = f.dimensions;
            const rules = d?.rules ?? {};
            const [width, height] = String(v).split("x").map(Number);
            if (
              !d?.size_modes.includes("dimensions") ||
              !/^[1-9]\d{0,5}x[1-9]\d{0,5}$/.test(String(v)) ||
              [width, height].some(
                (n) =>
                  n < d.min_dimension ||
                  n > d.max_dimension ||
                  n % (rules.dimension_multiple_of ?? 1) !== 0,
              ) ||
              width * height < (rules.min_total_pixels ?? 1) ||
              width * height > (rules.max_total_pixels ?? 1e12)
            )
              problem = "请选择预设或填写符合要求的宽x高";
          }
          if (typeof v === "string" && [...v].length < (f.minLength || 0))
            problem = "内容过短";
        }
      }
      if (problem) issues.push(k + " " + problem);
      const attrs = {
        "aria-label": k,
        value: String(v ?? ""),
        onChange: (
          e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
        ) => change(k, e.target.value || undefined),
      };
      return (
        <div className="schema-param" key={k}>
          <div>
            <strong className="mono">{k}</strong>
            <span className={required ? "schema-required" : ""}>
              {fixed ? "固定" : required ? "必填" : "可选"}
            </span>
            <small>
              {descriptions[k] || "模型参数 · " + (f.description || f.type)}
            </small>
          </div>
          <div>
            <small>默认值　{show(f.default)}</small>
            <small>可选值　{fixed ? show(b.fixed[k]) : limits(f)}</small>
          </div>
          <div>
            {fixed ? (
              <code>{show(b.fixed[k])} · 网关自动填入</code>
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
                <option value="">{required ? "请选择" : "不传此项"}</option>
                {choices.map((x) => (
                  <option
                    key={JSON.stringify(x)}
                    value={JSON.stringify(x)}
                    disabled={
                      k === "language" &&
                      !!x &&
                      !!langs &&
                      !langs.includes(String(x))
                    }
                  >
                    {f.voices?.[String(x)]?.name
                      ? f.voices[String(x)].name + " · " + x
                      : show(x)}
                  </option>
                ))}
              </select>
            ) : isText ? (
              <textarea {...attrs} rows={3} maxLength={f.maxLength} />
            ) : (
              <>
                <input
                  {...attrs}
                  type={number ? "number" : "text"}
                  min={f.minimum}
                  max={f.maximum}
                  maxLength={f.maxLength}
                  step={f.step ?? (f.type === "integer" ? 1 : "any")}
                  placeholder={
                    f.asset
                      ? "ast_…"
                      : k === "draft_parent"
                        ? "vid_…"
                        : required
                          ? "请填写"
                          : "留空不传"
                  }
                  list={f.sizes ? m.id + "-" + k : undefined}
                />
                {f.sizes && (
                  <datalist id={m.id + "-" + k}>
                    {f.sizes.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </datalist>
                )}
              </>
            )}
            {problem && <small className="schema-warning">{problem}</small>}
          </div>
        </div>
      );
    });
  if (
    params.background === "transparent" &&
    params.output_format &&
    params.output_format !== "png"
  )
    issues.push("透明背景需要 PNG 格式");
  if (Number(params.min_ratio) > Number(params.max_ratio))
    issues.push("宽高比下限超过上限");
  if (
    legacy &&
    mode === "image-to-video" &&
    assetIds(values.reference_assets ?? "").length !== 1
  )
    issues.push("图生视频需要一张参考图");
  if (b.type === "motion" && assetIds(values.mm ?? "").length !== 2)
    issues.push("动作驱动需要一张图片和一段视频");
  const body = {
    model: m.id,
    mode,
    schema_version: m.version,
    ...(legacy ? params : { model_parameters: params }),
  };
  const json = JSON.stringify(body, null, 2);
  const generate = format.startsWith("生成 ");
  const url =
    base + (generate ? m.schema.endpoint : "/v1/generations/validate");
  const blocked = !!b.reason || !m.enabled;
  return (
    <>
      {b.workflow && <p>{b.workflow.reason}</p>}
      {blocked && (
        <p className="schema-warning">{b.reason || "此模型已停用"}</p>
      )}
      {b.billing === "per_second" && <p>按秒计费，仅支持本地参数校验。</p>}
      {tab === tabs[0] ? (
        <>
          <div className="schema-note">
            <small>
              已填入示例值，默认值以模型声明为准。切换模式会重置参数。
            </small>
            <button onClick={() => update(initial(b))}>重置示例</button>
          </div>
          {inputs}
          <div className="schema-note">
            <small>填写参数仅更新示例，不会上传或提交。</small>
            <button
              className="primary"
              onClick={(e) => {
                e.currentTarget
                  .closest("details")
                  ?.scrollIntoView({ block: "start" });
                onExample();
              }}
            >
              查看请求示例 →
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="schema-note">
            <label>
              示例格式
              <select
                aria-label="示例格式"
                value={format}
                onChange={(e) => setFormat(e.target.value)}
              >
                <option>校验 cURL</option>
                <option>校验 Python</option>
                <option>校验 Node.js</option>
                <option>JSON</option>
                {b.billing !== "per_second" && (
                  <>
                    <option>生成 cURL</option>
                    <option>生成 Python</option>
                    <option>生成 Node.js</option>
                  </>
                )}
              </select>
            </label>
            <small>
              {format === "JSON" ? "请求体 · " + mode : "POST " + url}
            </small>
          </div>
          {issues.length > 0 && (
            <p role="status" className="schema-warning">
              请返回 Parameters 补全或修改　{issues.join("，")}
            </p>
          )}
          {format !== "JSON" && (
            <small>
              在终端将 Gateway Key 设为环境变量 LUMINA_KEY。
              {generate
                ? live
                  ? "执行生成会消耗额度。需设置唯一 IDEMPOTENCY_KEY 和与当前请求匹配的一次性 APPROVAL。"
                  : "请设置唯一 IDEMPOTENCY_KEY，执行后创建模拟任务。"
                : "仅校验参数，不提交任务。素材归属和其他组合限制由网关校验。"}
            </small>
          )}
          {!blocked && !issues.length ? (
            <Code value={codeExample(format, url, json, generate, live)} />
          ) : (
            <pre>{json}</pre>
          )}
        </>
      )}
    </>
  );
}
