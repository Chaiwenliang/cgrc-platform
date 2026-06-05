/** 策略管理枚举与字段中文映射 */

export const STRATEGY_DOMAIN_LABELS: Record<string, string> = {
  content: "内容治理",
  routing: "路由分发",
  register: "注册风控",
};

export const STRATEGY_STATUS_LABELS: Record<string, string> = {
  draft: "草稿（可激活）",
  active: "生效中",
  archived: "已归档（可再次激活）",
};

export const POLICY_BUNDLE_LABELS: Record<string, string> = {
  default: "默认策略包",
  strict: "严格策略包",
  lenient: "宽松策略包",
  demo_block_bundle: "演示拦截包",
};

export const POLICY_BUNDLE_PRESETS = Object.entries(POLICY_BUNDLE_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export const MATCH_SOURCE_LABELS: Record<string, string> = {
  keywords: "手动关键词",
  wordlist: "引用词表",
};

export const PUBLIC_VISIBILITY_LABELS: Record<string, string> = {
  hidden: "公众不可见",
  under_review: "审核中",
  visible: "公众可见",
  demoted: "降权展示",
  folded: "折叠展示",
  deleted: "已删除",
  unknown: "未知",
};

export const GOVERNANCE_DECISION_LABELS: Record<string, string> = {
  pass: "通过",
  block: "拦截",
  review: "送人审",
  demote: "降权",
  fold: "折叠",
  author_only: "仅自见",
};

export const STRATEGY_AUDIT_ACTION_LABELS: Record<string, string> = {
  "strategy.create": "创建策略",
  "strategy.update": "更新策略",
  "strategy.activate": "激活策略",
  "strategy.deactivate": "停用策略",
  "strategy.delete": "删除策略",
};

export const STRATEGY_FIELD_HINTS: Record<string, string> = {
  name: "name · 策略显示名，建议用英文 slug 或拼音",
  bundle: "bundle · 策略包 ID，与内容 policy_bundle 对应；同包内仅一条 active 策略生效",
  domain: "domain · 策略域：content / routing / register",
  status: "status · draft 可编辑，active 参与机审",
  action: "action · 命中后的处置动作",
  priority_tier: "priority_tier · P0–P3 优先级档位",
  match_source: "match_source · keywords 或 wordlist",
  notify_template_key: "notify_template_key · 私信通知模板 ID",
  likes_threshold: "likes_threshold · 内容点赞数达到该值才触发（可选）",
  reports_threshold: "reports_threshold · 内容举报数达到该值才触发（可选）",
};

export const STRATEGY_WIZARD_STEP_TIPS = {
  basic:
    "先明确业务目的与对应标准，再填写策略名称、策略包与处置动作。block/pass 为高置信直接处置，review 为存疑送人审。创建后为 draft，激活后对新增内容生效。",
  match: "配置标准引申出的命中约束：手动关键词或引用词表（list_key）。至少填写一项匹配条件。",
  scope: "可选：限制规则仅在特定点赞/举报数、产品或场景下生效；留空表示不限制。",
  routing: "机审 review 时指定人审/申诉队列；可选配置质检模式与模型预审/质检链路。留空走平台默认路由。",
  confirm: "核对配置摘要与 JSON 预览，确认无误后创建。创建后可在列表中激活并查看治理链路。",
  template: "选择代码模板并填写名称与策略包；模板内已含规则结构，适合高级用户。",
} as const;

export function strategyLabelFor(map: Record<string, string>, key: string, fallback?: string): string {
  if (!key) return "—";
  return map[key] ?? fallback ?? key;
}

export function formatBundleNote(bundle: string): string {
  const cn = POLICY_BUNDLE_LABELS[bundle];
  return cn ? `${cn}（${bundle}）` : bundle;
}

const PRIORITY_NUM_TO_TIER: Record<number, string> = {
  1: "P0",
  10: "P1",
  50: "P2",
  100: "P3",
};

export function inferPriorityTier(rule: { priority_tier?: string; priority?: number }): string | null {
  if (rule.priority_tier) return rule.priority_tier;
  if (rule.priority != null) {
    return PRIORITY_NUM_TO_TIER[rule.priority] ?? `P?(${rule.priority})`;
  }
  return null;
}

export function formatStrategyRuleHint(rule?: {
  action?: string;
  priority_tier?: string;
  priority?: number;
}): string {
  if (!rule?.action) return "";
  const action = strategyLabelFor(GOVERNANCE_DECISION_LABELS, rule.action);
  const tier = inferPriorityTier(rule);
  return tier ? `${action} · ${tier}` : action;
}
