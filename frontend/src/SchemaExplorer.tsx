import { useLocale, type Translate } from "./locale";
import { useState, type ComponentType } from "react";
import type { Model } from "./api";
import "./schema.css";

const descriptions: Record<string, [string, string]> = {
  prompt: ["Describe what to generate", "提示词，描述希望生成的内容"],
  negative_prompt: ["Describe what to avoid", "描述希望避免的内容"],
  text: ["Text to synthesize", "待合成的文本"],
  resolution: ["Output resolution", "输出分辨率"],
  aspect_ratio: ["Aspect ratio", "画面宽高比"],
  frames: ["Total video frames", "输出视频的总帧数"],
  duration: ["Duration in seconds", "视频时长（秒）"],
  with_audio: ["Generate audio", "是否生成音频"],
  seed: ["Random seed", "生成使用的随机种子"],
  prompt_extend: ["Expand prompt", "是否扩写提示词"],
  mm: [
    "Reference asset IDs from this workspace",
    "参考素材，填写当前工作区的素材 ID",
  ],
  img: ["Reference image asset ID", "参考图片的素材 ID"],
  reference_assets: ["Reference image asset ID", "参考图片的素材 ID"],
  camera_fixed: ["Fixed camera", "是否固定镜头"],
  camerafixed: ["Fixed camera", "是否固定镜头"],
  creative_rephraser: ["Creative prompt expansion", "控制提示词的创意扩写"],
  draft: ["Generate a draft", "是否生成草稿"],
  draft_parent: ["Reviewed draft task ID", "已查看的草稿任务 ID"],
  last_prompt_pic: ["Last frame asset ID", "尾帧图片的素材 ID"],
  first_prompt_pic: ["First frame asset ID", "首帧图片的素材 ID"],
  quality: ["Output quality", "输出质量"],
  image_size: ["Image size preset", "图片尺寸档位"],
  width: ["Image width", "图片宽度"],
  height: ["Image height", "图片高度"],
  force_single: ["Force a single image", "是否仅生成一张图片"],
  image_offset_end: ["Maximum output count", "本次生成的图片数量上限"],
  count: ["Image count", "生成图片数量"],
  optimize_prompt_options_mode: ["Prompt optimization mode", "提示词优化方式"],
  pitch: ["Pitch", "音调"],
  volume: ["Volume", "音量"],
  format: ["Audio format", "音频格式"],
  language: [
    "Language supported by the selected voice",
    "语音语言，受所选音色限制",
  ],
  voice_id: ["Voice", "合成语音使用的音色"],
  sample_rate: ["Sample rate", "音频采样率"],
  speed_ratio: ["Speech speed", "语速调节"],
  "X-Api-Resource-Id": ["Speech resource ID", "语音服务资源标识"],
  size: ["Image dimensions or pixel area", "输出图片尺寸或像素面积"],
  max_ratio: ["Maximum aspect ratio", "宽高比上限"],
  min_ratio: ["Minimum aspect ratio", "宽高比下限"],
  background: [
    "Background type. Transparency requires PNG.",
    "背景类型，透明背景须使用 PNG",
  ],
  output_format: ["Image format", "图片输出格式"],
  cot_mode: ["Reasoning mode", "推理模式"],
  close_search: ["Disable search", "是否关闭搜索"],
  allow_llm_fallback: [
    "Use original prompt if expansion fails",
    "扩写失败时是否使用原提示词",
  ],
  use_pre_llm: [
    "Rewrite prompt with a language model",
    "是否用语言模型改写提示词",
  ],
  model_version: ["Provider model version", "上游模型版本"],
  guidance_scale: ["Text guidance strength", "文本对画面的引导强度"],
  pre_llm_result: ["Custom expanded prompt", "自定义提示词扩写结果"],
  pre_vlm_version: ["Vision model version", "视觉意图模型版本"],
  cfg_rescale_factor: [
    "Denoising distribution scale",
    "调整去噪分布的缩放因子",
  ],
  multi_max_cfg_time: [
    "Maximum multi-image guidance time",
    "多图编辑引导时间上限",
  ],
  multi_min_cfg_time: [
    "Minimum multi-image guidance time",
    "多图编辑引导时间下限",
  ],
  single_max_cfg_time: [
    "Maximum single-image guidance time",
    "单图编辑引导时间上限",
  ],
  single_min_cfg_time: [
    "Minimum single-image guidance time",
    "单图编辑引导时间下限",
  ],
  multi_edit_guidance_weight: [
    "Multi-image text guidance weight",
    "多图编辑的文本引导权重",
  ],
  single_edit_guidance_weight: [
    "Single-image text guidance weight",
    "单图编辑的文本引导权重",
  ],
  multi_edit_guidance_weight_image: [
    "Multi-image source guidance weight",
    "多图编辑的原图引导权重",
  ],
  single_edit_guidance_weight_image: [
    "Single-image source guidance weight",
    "单图编辑的原图引导权重",
  ],
  scale: ["Text influence", "文本描述的影响强度"],
  llm_seed: ["Prompt expansion seed", "提示词扩写的随机种子"],
  i2i_strength: [
    "Image strength. Lower values stay closer to the source.",
    "图生图强度，较低值更接近原图",
  ],
  req_schedule_conf: ["Aesthetic enhancement", "美学增强配置"],
  ddim_steps: ["Sampling steps", "推理采样步数"],
  final_linear_steps: [
    "Low-noise steps, below total sampling steps",
    "低噪区域推理步数，应小于总采样步数",
  ],
};
const modes: Record<string, [string, string]> = {
  x2v: ["Multimodal video", "多模态生视频"],
  "x2v-text": ["Text to video", "文生视频"],
  "x2v-image": ["Image to video", "图生视频"],
  i2v: ["Image to video", "图生视频"],
  flf: ["First and last frames to video", "首尾帧生视频"],
  "flf-first_last_frame": ["First and last frames to video", "首尾帧生视频"],
  motion: ["Motion transfer", "动作驱动"],
  t2i: ["Text to image", "文生图"],
  i2i: ["Image to image", "图生图"],
  t2a: ["Text to audio", "文本生成音频"],
  ta2a: ["Text and audio input", "文本与音频输入"],
  edit: ["Video editing", "视频编辑"],
  "edit-video": ["Video editing", "视频编辑"],
  ev: ["Video extension", "视频续写"],
  "ev-video": ["Video extension", "视频续写"],
  t2i2v: ["Text via image to video", "文本经图片生成视频"],
  "text-to-video": ["Text to video", "文生视频"],
  "image-to-video": ["Image to video", "图生视频"],
};
export function fieldTitle(tr: Translate, key: string) {
  return Object.hasOwn(descriptions, key) ? tr(...descriptions[key]) : "";
}
export function schemaReason(tr: Translate, reason = "") {
  const reasons: Record<string, string> = {
    "480p 草稿，须单独审批。查看后才能另行申请定稿。":
      "480p draft requires separate approval. Review before requesting the final.",
    "需填写已查看的本地草稿任务 ID，定稿将独立估算与审批。":
      "Enter a reviewed local draft task ID. The final requires a separate estimate and approval.",
    "未知字段结构 ": "Unknown field structure ",
    "缺少必填字段示例 ": "Missing required example for ",
    缺少媒体类型: "Media type missing",
    缺少已声明字段: "Declared field missing",
    "CLI 已禁用": "CLI disabled",
    未识别模式: "Unknown mode",
  };
  const key = Object.keys(reasons).find((k) => reason.startsWith(k));
  return key ? tr(reasons[key] + reason.slice(key.length), reason) : reason;
}
export function modeTitle(tr: Translate, id: string) {
  const base = id.replace(/-(draft|final)$/, "");
  return Object.hasOwn(modes, base)
    ? tr(...modes[base]) +
        (id.endsWith("-draft")
          ? tr(" · Draft", " · 草稿")
          : id.endsWith("-final")
            ? tr(" · Final", " · 定稿")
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
function show(tr: Translate, x: Value | undefined) {
  return x === undefined
    ? tr("Not specified", "未声明")
    : x === ""
      ? tr('"" (automatic)', '""（自动）')
      : String(x);
}
function choicesFor(f: Field) {
  return f.enum ?? (f.type === "boolean" ? [true, false] : undefined);
}
function limits(tr: Translate, f: Field) {
  const choices = choicesFor(f);
  const d = f.dimensions;
  if (f.asset)
    return (
      (f.accept ?? [])
        .map(
          (x) =>
            ({
              img: tr("Image", "图片"),
              video: tr("Video", "视频"),
              audio: tr("Audio", "音频"),
            })[x] ?? x,
        )
        .join(" / ") +
      (f.type === "array"
        ? tr(" · Separate IDs with commas", " · 多个 ID 用逗号分隔")
        : tr(" · One ID", " · 单个 ID"))
    );
  const info = [
    choices
      ? choices.length > 8
        ? tr("Total ", "共 ") +
          choices.length +
          tr(" options in the menu", " 项，见下拉菜单")
        : choices.map((x) => show(tr, x)).join(" / ")
      : null,
    f.sizes?.join(" / "),
    d?.size_modes.includes("dimensions")
      ? tr("Width x height, each side ", "宽x高，每边 ") +
        d.min_dimension +
        "–" +
        d.max_dimension +
        " px"
      : null,
    d?.rules?.dimension_multiple_of
      ? tr("Side length must be a multiple of ", "边长为 ") +
        d.rules.dimension_multiple_of +
        tr(" ", " 的倍数")
      : null,
    d?.rules?.min_total_pixels
      ? tr("Minimum ", "最少 ") +
        d.rules.min_total_pixels +
        tr(" pixels", " 像素")
      : null,
    d?.rules?.max_total_pixels
      ? tr("Maximum ", "最多 ") +
        d.rules.max_total_pixels +
        tr(" pixels", " 像素")
      : null,
    f.minimum != null ? "≥ " + f.minimum : null,
    f.maximum != null ? "≤ " + f.maximum : null,
    f.step ? tr("Step ", "步长 ") + f.step : null,
    f.minLength
      ? tr("At least ", "至少 ") + f.minLength + tr(" characters", " 字符")
      : null,
    f.maxLength
      ? tr("Maximum ", "最多 ") + f.maxLength + tr(" characters", " 字符")
      : null,
  ].filter(Boolean);
  return (
    info.join(" · ") ||
    ({
      string: tr("Free text", "自由文本"),
      integer: tr("Integer", "整数"),
      number: tr("Number", "数值"),
    }[f.type] ??
      f.type)
  );
}
const assetIds = (v: Value) =>
  String(v)
    .split(/[,，\s]+/)
    .filter(Boolean);
function curlExample(
  tr: Translate,
  url: string,
  json: string,
  generate: boolean,
  live: boolean,
) {
  const lines = [
    "curl --fail-with-body -sS -X POST " + JSON.stringify(url),
    tr(
      '-H "Authorization: Bearer ${LUMINA_KEY:?Set your Gateway key first}"',
      '-H "Authorization: Bearer ${LUMINA_KEY:?请先设置 Gateway Key}"',
    ),
    '-H "Content-Type: application/json"',
  ];
  if (generate) {
    lines.push(
      tr(
        '-H "Idempotency-Key: ${IDEMPOTENCY_KEY:?Set a unique request ID}"',
        '-H "Idempotency-Key: ${IDEMPOTENCY_KEY:?请设置唯一请求标识}"',
      ),
    );
    if (live)
      lines.push(
        tr(
          '-H "X-Approval: ${APPROVAL:?Obtain one-time approval for this request}"',
          '-H "X-Approval: ${APPROVAL:?请先获取本次请求的一次性审批凭证}"',
        ),
      );
  }
  lines.push("--data-binary '" + json.replaceAll("'", "'\\''") + "'");
  return lines.join(" \\\n  ");
}
export function codeExample(
  tr: Translate,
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
  return curlExample(tr, url, json, generate, live);
}
export function SchemaExplorer(props: Props) {
  const { tr } = useLocale();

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
      <summary>{tr("View schema", "查看参数定义")}</summary>
      {loaded && (
        <>
          <div className="schema-nav">
            <div role="group" aria-label={tr("Schema view", "Schema 视图")}>
              {tabs.map((t) => (
                <button
                  key={t}
                  aria-pressed={tab === t}
                  onClick={() => setTab(t)}
                >
                  {tr(t, ["参数", "请求示例", "原始定义"][tabs.indexOf(t)])}
                </button>
              ))}
            </div>
            {tab !== tabs[2] && (
              <label>
                {tr("Mode", "模式")}
                <select
                  aria-label={tr("Generation mode", "生成模式")}
                  value={mode}
                  onChange={(e) => setMode(e.target.value)}
                >
                  {options.map((o) => (
                    <option key={o} value={o}>
                      {modeTitle(tr, o)}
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
  const { tr } = useLocale();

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
          if (required) problem = tr("Required", "请填写");
        } else {
          const x = multi
            ? assetIds(v)
            : number
              ? Number(v)
              : f.asset
                ? String(v).trim()
                : v;
          params[k] = x;
          if (required && v === "") problem = tr("Required", "请填写");
          if (
            number &&
            (!Number.isFinite(Number(x)) ||
              Number(x) < (f.minimum ?? -Infinity) ||
              Number(x) > (f.maximum ?? Infinity) ||
              (f.type === "integer" && !Number.isInteger(Number(x))))
          )
            problem = tr("Check the numeric range", "请检查数值范围");
          if (
            f.asset &&
            (!assetIds(v).length ||
              assetIds(v).some((id) => !/^ast_[\w-]+$/.test(id)) ||
              (!multi && assetIds(v).length !== 1))
          )
            problem = tr(
              "Enter an asset ID starting with ast_",
              "请输入 ast_ 开头的素材 ID",
            );
          if (k === "draft_parent" && !/^vid_[\w-]+$/.test(String(v)))
            problem = tr("Enter a draft task ID", "请填写草稿任务 ID");
          if (number && f.step) {
            const steps = (Number(x) - (f.minimum ?? 0)) / f.step;
            if (Math.abs(steps - Math.round(steps)) > 1e-7)
              problem = tr("Check the step size", "请按步长填写");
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
              problem = tr(
                "Choose a preset or enter valid width x height",
                "请选择预设或填写符合要求的宽x高",
              );
          }
          if (typeof v === "string" && [...v].length < (f.minLength || 0))
            problem = tr("Too short", "内容过短");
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
              {fixed
                ? tr("Fixed", "固定")
                : required
                  ? tr("Required", "必填")
                  : tr("Optional", "可选")}
            </span>
            <small>
              {fieldTitle(tr, k) ||
                tr("Model parameter · ", "模型参数 · ") +
                  (f.description || f.type)}
            </small>
          </div>
          <div>
            <small>
              {tr("Default", "默认值")}　{show(tr, f.default)}
            </small>
            <small>
              {tr("Options", "可选值")}　
              {fixed ? show(tr, b.fixed[k]) : limits(tr, f)}
            </small>
          </div>
          <div>
            {fixed ? (
              <code>
                {show(tr, b.fixed[k])}{" "}
                {tr("· Filled by the gateway", "· 网关自动填入")}
              </code>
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
                <option value="">
                  {required
                    ? tr("Select", "请选择")
                    : tr("Omit this field", "不传此项")}
                </option>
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
                      : show(tr, x)}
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
                          ? tr("Required", "请填写")
                          : tr("Leave blank to omit", "留空不传")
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
    issues.push(tr("Transparency requires PNG", "透明背景需要 PNG 格式"));
  if (Number(params.min_ratio) > Number(params.max_ratio))
    issues.push(
      tr("Minimum aspect ratio exceeds maximum", "宽高比下限超过上限"),
    );
  if (
    legacy &&
    mode === "image-to-video" &&
    assetIds(values.reference_assets ?? "").length !== 1
  )
    issues.push(
      tr("Image to video needs one reference image", "图生视频需要一张参考图"),
    );
  if (b.type === "motion" && assetIds(values.mm ?? "").length !== 2)
    issues.push(
      tr(
        "Motion transfer needs one image and one video",
        "动作驱动需要一张图片和一段视频",
      ),
    );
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
      {b.workflow && <p>{schemaReason(tr, b.workflow.reason)}</p>}
      {blocked && (
        <p className="schema-warning">
          {schemaReason(tr, b.reason) || tr("Model disabled", "此模型已停用")}
        </p>
      )}
      {b.billing === "per_second" && (
        <p>
          {tr(
            "Per-second billing. Local validation only.",
            "按秒计费，仅支持本地参数校验。",
          )}
        </p>
      )}
      {tab === tabs[0] ? (
        <>
          <div className="schema-note">
            <small>
              {tr(
                "Examples are prefilled. The model defines defaults. Changing mode resets parameters.",
                "已填入示例值，默认值以模型声明为准。切换模式会重置参数。",
              )}
            </small>
            <button onClick={() => update(initial(b))}>
              {tr("Reset example", "重置示例")}
            </button>
          </div>
          {inputs}
          <div className="schema-note">
            <small>
              {tr(
                "Editing only updates the example. Nothing is uploaded or submitted.",
                "填写参数仅更新示例，不会上传或提交。",
              )}
            </small>
            <button
              className="primary"
              onClick={(e) => {
                e.currentTarget
                  .closest("details")
                  ?.scrollIntoView({ block: "start" });
                onExample();
              }}
            >
              {tr("View request example →", "查看请求示例 →")}
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="schema-note">
            <label>
              {tr("Example format", "示例格式")}
              <select
                aria-label={tr("Example format", "示例格式")}
                value={format}
                onChange={(e) => setFormat(e.target.value)}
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
                <option>JSON</option>
                {b.billing !== "per_second" && (
                  <>
                    <option value="生成 cURL">
                      {tr("Generate cURL", "生成 cURL")}
                    </option>
                    <option value="生成 Python">
                      {tr("Generate Python", "生成 Python")}
                    </option>
                    <option value="生成 Node.js">
                      {tr("Generate Node.js", "生成 Node.js")}
                    </option>
                  </>
                )}
              </select>
            </label>
            <small>
              {format === "JSON"
                ? tr("Request body · ", "请求体 · ") + mode
                : "POST " + url}
            </small>
          </div>
          {issues.length > 0 && (
            <p role="status" className="schema-warning">
              {tr(
                "Return to Parameters and check",
                "请返回 Parameters 补全或修改",
              )}
              　{issues.join(tr(", ", "，"))}
            </p>
          )}
          {format !== "JSON" && (
            <small>
              {tr(
                "Set LUMINA_KEY in your terminal to your Gateway key.",
                "在终端将 Gateway Key 设为环境变量 LUMINA_KEY。",
              )}
              {generate
                ? live
                  ? tr(
                      "Generation spends credits. Supply a unique IDEMPOTENCY_KEY and a matching one-time APPROVAL.",
                      "执行生成会消耗额度。需设置唯一 IDEMPOTENCY_KEY 和与当前请求匹配的一次性 APPROVAL。",
                    )
                  : tr(
                      "Set a unique IDEMPOTENCY_KEY to create a mock task.",
                      "请设置唯一 IDEMPOTENCY_KEY，执行后创建模拟任务。",
                    )
                : tr(
                    "Validation only. The gateway checks asset ownership and parameter combinations without submitting a task.",
                    "仅校验参数，不提交任务。素材归属和其他组合限制由网关校验。",
                  )}
            </small>
          )}
          {!blocked && !issues.length ? (
            <Code value={codeExample(tr, format, url, json, generate, live)} />
          ) : (
            <pre>{json}</pre>
          )}
        </>
      )}
    </>
  );
}
