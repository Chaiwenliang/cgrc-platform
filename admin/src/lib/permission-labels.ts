/** 权限目录分组与角色默认 — 与 cgrc/services/admin_permissions.py 保持同步 */

export const PERMISSION_GROUP_ORDER = ["浏览", "人审", "申诉", "策略", "标准", "管理"] as const;

export const PERMISSION_GROUP_LABELS: Record<string, string> = {
  浏览: "浏览与咨询",
  人审: "人审作业",
  申诉: "申诉作业",
  策略: "策略与词库",
  标准: "治理标准",
  管理: "平台管理",
};

export const PERMISSION_HINTS: Record<string, string> = {
  view_dashboard: "业务看板页：内容/人审/申诉概览指标",
  view_content: "内容明细页：检索与治理链路 trace",
  manage_content: "内容明细页：人工修正治理结论（平台管理员/业务负责人）",
  view_audit_logs: "操作日志页：配置与业务操作记录",
  use_assistant: "右下角治理助手（只读咨询）",
  manage_reviews: "人审队列全部能力（含认领、裁定；覆盖下方两项）",
  claim_reviews: "人审任务认领",
  decide_reviews: "人审任务裁定",
  manage_appeals: "申诉队列全部能力（含认领、裁定；覆盖下方两项）",
  claim_appeals: "申诉任务认领",
  decide_appeals: "申诉任务裁定",
  manage_strategies: "策略管理、词库管理：新建/编辑规则与词表",
  activate_strategies: "策略激活与停用（manage_strategies 已含此项）",
  view_standards: "标准管理页只读访问",
  manage_standards: "标准创建、版本发布与归档（含 view_standards）",
  manage_queues: "队列配置：新建/编辑匹配规则",
  manage_apps: "App 录入、模型配置、接入与 Webhook",
  delete_apps: "删除 App（高危，仅平台管理员默认拥有）",
  manage_users: "用户管理：新增/删除账号与权限",
};

/** 角色默认权限（未勾选自定义时使用） */
export const ROLE_DEFAULT_PERMISSIONS: Record<string, string[]> = {
  platform_admin: Object.keys(PERMISSION_HINTS),
  app_admin: [
    "view_dashboard",
    "view_content",
    "manage_content",
    "view_audit_logs",
    "manage_reviews",
    "manage_appeals",
    "manage_strategies",
    "activate_strategies",
    "view_standards",
    "manage_standards",
    "manage_queues",
    "manage_apps",
    "use_assistant",
  ],
  supervisor: [
    "view_dashboard",
    "view_content",
    "view_audit_logs",
    "manage_reviews",
    "manage_appeals",
    "view_standards",
    "use_assistant",
  ],
  reviewer: ["claim_reviews", "decide_reviews", "claim_appeals", "decide_appeals", "use_assistant"],
};

export function expandPermissions(keys: string[]): Set<string> {
  const expanded = new Set(keys);
  if (expanded.has("manage_reviews")) {
    expanded.add("claim_reviews");
    expanded.add("decide_reviews");
  }
  if (expanded.has("manage_appeals")) {
    expanded.add("claim_appeals");
    expanded.add("decide_appeals");
  }
  if (expanded.has("manage_strategies")) expanded.add("activate_strategies");
  if (expanded.has("manage_standards")) expanded.add("view_standards");
  return expanded;
}

export function roleDefaultPermissions(role: string): string[] {
  return ROLE_DEFAULT_PERMISSIONS[role] ?? ROLE_DEFAULT_PERMISSIONS.reviewer;
}

export function effectivePermissionKeys(role: string, custom: string[] | undefined | null): string[] {
  if (custom && custom.length > 0) return [...expandPermissions(custom)];
  return [...expandPermissions(roleDefaultPermissions(role))];
}

export function groupCatalog<T extends { key: string; group: string }>(items: T[]): Array<{ group: string; items: T[] }> {
  const map = new Map<string, T[]>();
  for (const item of items) {
    const g = item.group || "其他";
    map.set(g, [...(map.get(g) ?? []), item]);
  }
  const ordered: Array<{ group: string; items: T[] }> = PERMISSION_GROUP_ORDER.filter((g) => map.has(g)).map((g) => ({
    group: g,
    items: map.get(g)!,
  }));
  for (const [group, groupItems] of map) {
    if (!(PERMISSION_GROUP_ORDER as readonly string[]).includes(group)) {
      ordered.push({ group, items: groupItems });
    }
  }
  return ordered;
}

export function permissionLabel(catalog: Array<{ key: string; label: string }>, key: string): string {
  return catalog.find((p) => p.key === key)?.label ?? key;
}

export function formatPermissionSummary(
  catalog: Array<{ key: string; label: string; group: string }>,
  role: string,
  custom: string[] | undefined | null,
): string {
  if (custom && custom.length > 0) {
    return custom.map((k) => permissionLabel(catalog, k)).join("、");
  }
  return `角色默认（${roleDefaultPermissions(role).length} 项）`;
}
