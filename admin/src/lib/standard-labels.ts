/** 治理标准枚举与字段的中文映射（英文 key 仅作系统值 / 备注） */

export const STANDARD_DOMAIN_LABELS: Record<string, string> = {
  content_safety: "内容安全",
  review_ops: "人审运营",
  appeal_ops: "申诉运营",
  registration: "注册风控",
  exposure: "曝光治理",
  user_penalty: "用户处罚",
  platform_policy: "平台政策",
  general: "通用",
};

export const STANDARD_CATEGORY_LABELS: Record<string, string> = {
  policy: "政策规范",
  procedure: "操作流程",
  definition: "术语定义",
  checklist: "检查清单",
};

export const STANDARD_STATUS_LABELS: Record<string, string> = {
  draft: "草稿",
  pending_confirm: "待确认",
  active: "生效中",
  deprecated: "已废止",
};

export const VERSION_STATUS_LABELS: Record<string, string> = {
  draft: "草稿",
  pending_confirm: "待确认",
  active: "生效",
  superseded: "已替代",
};

export const RELATED_MODULE_LABELS: Record<string, string> = {
  strategies: "策略",
  wordlists: "词库",
  queues: "队列",
  reviews: "人审",
  appeals: "申诉",
  content: "内容",
  penalties: "处罚",
  registrations: "注册",
  metrics: "指标",
  users: "用户",
};

export const REQUIREMENT_STATUS_LABELS: Record<string, string> = {
  draft: "草稿",
  tracking: "跟踪中",
  verified: "已验证",
  closed: "已关闭",
};

export const STANDARD_FIELD_HINTS: Record<string, string> = {
  standard_key: "standard_key · 系统内唯一标识，创建后不可改",
  domain: "domain · 业务板块",
  category: "category · 文档类型",
  status: "status · 标准生命周期状态",
  version_status: "version.status · 版本状态",
  version_label: "version_label · 版本显示名，如 v1.0",
  policy_bundle: "policy_bundle · 关联策略包 ID，与策略 bundle 一致",
  bound_queue_keys: "bound_queue_keys · 审核页优先匹配的人审队列 key（如 review_comment）",
  bound_scenes: "bound_scenes · 审核页优先匹配的内容场景（post/comment/ad）",
  related_modules: "related_modules · 关联中台模块",
  ref_code: "ref_code · 需求/跟踪项编号",
  requirement_status: "status · 跟踪项状态",
  approved_by: "approved_by · 批准人账号",
  tags: "tags · 检索标签，多个用顿号分隔",
  business_contacts: "business_contacts · 业务接口人，多个用顿号分隔",
  minutes_link: "minutes_link · 飞书文档/妙记/会议纪要链接",
  successor_standard_key: "successor_standard_key · 废止后由哪条标准替代（填写对方 standard_key）",
};

export const STANDARD_AUDIT_ACTION_LABELS: Record<string, string> = {
  standard_create: "创建标准",
  standard_update: "更新标准",
  standard_deprecate: "废止标准",
  standard_delete: "删除标准",
  standard_version_create: "新建版本",
  standard_version_update: "更新版本",
  standard_version_submit: "提交确认",
  standard_version_activate: "发布生效",
};

export const STANDARD_DOMAIN_OPTIONS = Object.entries(STANDARD_DOMAIN_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export const STANDARD_CATEGORY_OPTIONS = Object.entries(STANDARD_CATEGORY_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export const STANDARD_STATUS_OPTIONS = Object.entries(STANDARD_STATUS_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export const RELATED_MODULE_OPTIONS = Object.entries(RELATED_MODULE_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export function labelFor(map: Record<string, string>, key: string, fallback = "未映射"): string {
  if (!key) return "—";
  return map[key] ?? fallback;
}

export function hasLabel(map: Record<string, string>, key: string): boolean {
  return Boolean(key && map[key]);
}

/** 中文主文案 + 英文系统值（用于 tooltip 或副标题） */
export function formatEnumNote(map: Record<string, string>, key: string): string {
  if (!key) return "—";
  const cn = map[key];
  if (cn) return `${cn}（${key}）`;
  return `${key}（未映射，请联系管理员补充字典）`;
}

export function formatRelatedModules(keys?: string[]): string {
  if (!keys?.length) return "—";
  return keys.map((k) => formatEnumNote(RELATED_MODULE_LABELS, k)).join("、");
}

export function formatTags(tags?: string[]): string {
  if (!tags?.length) return "—";
  return tags.join("、");
}
