/** 模型配置槽位与字段中文说明 */

import type { ModelSlotCatalogItem } from "../api/client";

/** 与后端 SLOT_CATALOG 对齐；API 缺项时用于补全（含治理助手） */
export const MODEL_SLOT_CATALOG_FALLBACK: ModelSlotCatalogItem[] = [
  {
    key: "content_pre_review",
    label: "内容预审",
    description: "内容治理链路：策略/词库前的模型预判断",
    pipeline: "content",
  },
  {
    key: "content_qc",
    label: "内容质检",
    description: "内容治理链路：机审后的模型复核",
    pipeline: "content",
  },
  {
    key: "appeal_pre_review",
    label: "申诉预审",
    description: "申诉提交后、送人审前的模型路由/驳回",
    pipeline: "appeal",
  },
  {
    key: "appeal_qc",
    label: "申诉质检",
    description: "申诉机审或人审后的模型复核（可选）",
    pipeline: "appeal",
  },
  {
    key: "assistant",
    label: "治理助手",
    description: "管理台右下角助手对话；未配置 LLM 时自动降级为离线汇总模式",
    pipeline: "assistant",
  },
];

const MODEL_SLOT_CATALOG_ORDER = MODEL_SLOT_CATALOG_FALLBACK.map((s) => s.key);

export function mergeModelCatalog(slots: ModelSlotCatalogItem[]): ModelSlotCatalogItem[] {
  const map = new Map<string, ModelSlotCatalogItem>();
  for (const fb of MODEL_SLOT_CATALOG_FALLBACK) {
    map.set(fb.key, { ...fb });
  }
  for (const slot of slots) {
    const prev = map.get(slot.key);
    map.set(slot.key, prev ? { ...prev, ...slot } : slot);
  }
  return MODEL_SLOT_CATALOG_ORDER.map((key) => map.get(key)).filter(
    (slot): slot is ModelSlotCatalogItem => Boolean(slot),
  );
}

export const MODEL_PIPELINE_LABELS: Record<string, string> = {
  content: "内容治理",
  appeal: "申诉",
  assistant: "治理助手",
};

export const MODEL_PIPELINE_TIPS: Record<string, string> = {
  content:
    "内容发布/更新时，机审流水线依次可调用预审与质检模型。在策略管理中可设置 inherit（继承本页）或 enforce。",
  appeal: "用户提交申诉后的机审路由与复核。申诉预审与 App 接入配置中的 appeal_machine_review 配合使用。",
  assistant:
    "管理台右下角「助手」对话槽位。关闭 LLM 时仍可用离线汇总模式；配置后走 OpenAI 兼容接口。平台 assistant.* 与 config.yaml 对应。",
};

export const MODEL_SLOT_HINTS: Record<string, string> = {
  content_pre_review:
    "内容进入机审前，模型先给出通过/送人审/拦截建议。策略可设为 inherit（继承本页）或 enforce（强制走模型）。",
  content_qc: "机审或规则命中后，模型复核结论；人审页会展示「模型参考」供审核员参考。",
  appeal_pre_review:
    "用户提交申诉后、进人工队列前，模型可自动驳回明显无效申诉或路由到人审（见 App 接入配置）。",
  appeal_qc: "申诉处理过程中的可选复核步骤；未接入调用时仅保存配置。",
  assistant:
    "运营咨询助手：只读查询业务看板/内容链路/标准等，给出分析与操作步骤。未配置 LLM 时自动降级为离线汇总。",
};

export const MODEL_SLOT_OFF_HINTS: Record<string, string> = {
  assistant: "关闭 LLM 接口；助手仍以离线汇总模式回答（只读查询 + 操作步骤建议）。",
};

export const MODEL_FIELD_HINTS = {
  page:
    "统一管理五个 LLM 槽位：内容预审/质检、申诉预审/质检、治理助手。平台默认来自 config.yaml；此处按 App 覆盖。",
  platform_defaults:
    "只读预览：运维在 config.yaml（assistant.* / models.*）或 CGRC_* 环境变量中配置。API Key 仅存服务端。",
  slot_mode:
    "关闭：本 App 不启用该槽位 LLM。跟随平台：使用下方平台默认地址与模型。自定义：填写本 App 专属接口。",
  base_url: "OpenAI 兼容 API 根地址，例如 http://llm.internal/v1。不含 /chat/completions 路径。",
  model: "模型 ID，与接口提供方一致，例如 gpt-4o-mini 或 default。",
  timeout_seconds: "单次调用超时（秒），建议 15–60；留空则使用平台默认。",
  api_key: "密钥在服务端 config.yaml 配置，管理台不可见；未配置时调用可能失败。",
  retention_days: "助手对话审计日志保留天数，仅在 config.yaml assistant.retention_days 配置，App 不可覆盖。",
} as const;

export type ModelSlotMode = "off" | "platform" | "custom";

export function slotModeFromConfig(cfg: { enabled: boolean; use_platform_default: boolean }): ModelSlotMode {
  if (!cfg.enabled) return "off";
  if (cfg.use_platform_default) return "platform";
  return "custom";
}

export function configFromSlotMode(mode: ModelSlotMode): { enabled: boolean; use_platform_default: boolean } {
  if (mode === "off") return { enabled: false, use_platform_default: true };
  if (mode === "platform") return { enabled: true, use_platform_default: true };
  return { enabled: true, use_platform_default: false };
}

export function validateSlotOverride(
  slotKey: string,
  cfg: { enabled: boolean; use_platform_default: boolean; base_url?: string; model?: string },
): string | null {
  const mode = slotModeFromConfig(cfg);
  if (mode === "custom") {
    if (!cfg.base_url?.trim()) return "自定义模式须填写 API 地址";
    if (!cfg.model?.trim()) return "自定义模式须填写模型名";
    if (!/^https?:\/\//i.test(cfg.base_url.trim())) return "API 地址应以 http:// 或 https:// 开头";
  }
  if (mode === "platform" && slotKey === "assistant") {
    return null;
  }
  return null;
}

export function validateAllSlotOverrides(
  overrides: Record<string, { enabled: boolean; use_platform_default: boolean; base_url?: string; model?: string }>,
  slotKeys: string[],
): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const key of slotKeys) {
    const err = validateSlotOverride(key, overrides[key] ?? { enabled: false, use_platform_default: true });
    if (err) errors[key] = err;
  }
  return errors;
}

export const MODEL_SLOT_MODE_OPTIONS: Array<{ value: ModelSlotMode; label: string; hint: string; short: string }> = [
  { value: "off", label: "关闭", short: "不调用", hint: "本 App 不启用此槽位 LLM" },
  { value: "platform", label: "跟随平台", short: "平台默认", hint: "使用 config.yaml 中的地址与模型" },
  { value: "custom", label: "自定义", short: "App 专属", hint: "填写本 App 专属 API 地址与模型名" },
];

export const MODEL_SLOT_MODE_SHORT: Record<ModelSlotMode, string> = {
  off: "关闭",
  platform: "平台",
  custom: "自定义",
};

export function modeLabel(mode: ModelSlotMode): string {
  return MODEL_SLOT_MODE_OPTIONS.find((o) => o.value === mode)?.label ?? mode;
}

export function previewEffectiveSlot(
  mode: ModelSlotMode,
  override: { base_url?: string; model?: string; timeout_seconds?: number | null },
  platform?: { base_url?: string; model?: string; api_key_configured?: boolean },
): { summary: string; warn?: string } {
  if (mode === "off") {
    return { summary: "本 App 不调用此槽位 LLM" };
  }
  if (mode === "platform") {
    const url = platform?.base_url?.trim() || "（平台未配置）";
    const model = platform?.model || "—";
    let warn: string | undefined;
    if (!platform?.base_url?.trim()) {
      warn = "平台默认未配置 API 地址，助手将离线降级，其他槽位可能跳过";
    } else if (!platform?.api_key_configured) {
      warn = "平台 API Key 未配置，调用可能失败";
    }
    return { summary: `${url} · 模型 ${model}`, warn };
  }
  const url = override.base_url?.trim() || "";
  const model = override.model?.trim() || "";
  if (!url || !model) {
    return {
      summary: "自定义接口未填完整",
      warn: !url ? "请填写 API 地址" : "请填写模型名",
    };
  }
  if (!/^https?:\/\//i.test(url)) {
    return { summary: `${url} · 模型 ${model}`, warn: "API 地址应以 http:// 或 https:// 开头" };
  }
  const timeout = override.timeout_seconds != null ? `${override.timeout_seconds}s` : "平台默认超时";
  return { summary: `${url} · 模型 ${model} · ${timeout}` };
}

export function validateModelOverrides(
  overrides: Record<string, { enabled: boolean; use_platform_default: boolean; base_url?: string; model?: string }>,
  slotLabels: Record<string, string>,
): string | null {
  for (const [key, cfg] of Object.entries(overrides)) {
    const err = validateSlotOverride(key, cfg);
    if (err) {
      const label = slotLabels[key] ?? key;
      return `「${label}」${err}`;
    }
  }
  return null;
}

export function modelLabelFor(map: Record<string, string>, key: string): string {
  if (!key) return "—";
  return map[key] ?? key;
}
