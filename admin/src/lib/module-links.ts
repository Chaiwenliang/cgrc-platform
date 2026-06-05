/** 标准关联模块 → 管理台路由 */

export type ModuleLink = {
  path: string;
  label: string;
  /** 附加 query，如 bundle 筛选 */
  buildSearch?: (ctx: { bundle?: string }) => string;
};

export const MODULE_LINKS: Record<string, ModuleLink> = {
  strategies: {
    path: "/strategies",
    label: "策略管理",
    buildSearch: ({ bundle }) => (bundle ? `?bundle=${encodeURIComponent(bundle)}` : ""),
  },
  wordlists: { path: "/wordlists", label: "词库管理" },
  queues: {
    path: "/queues",
    label: "队列配置",
    buildSearch: ({ bundle }) => (bundle ? `?bundle=${encodeURIComponent(bundle)}` : ""),
  },
  reviews: { path: "/reviews", label: "人审队列" },
  appeals: { path: "/appeals", label: "申诉队列" },
  content: { path: "/content", label: "内容明细" },
  penalties: { path: "/content", label: "处罚台账" },
  registrations: { path: "/registrations", label: "注册事件" },
  metrics: { path: "/", label: "业务看板" },
  users: { path: "/users", label: "用户管理" },
};

export function moduleHref(moduleKey: string, ctx: { bundle?: string } = {}): string | null {
  const link = MODULE_LINKS[moduleKey];
  if (!link) return null;
  const search = link.buildSearch?.(ctx) ?? "";
  return `${link.path}${search}`;
}

export function strategiesBundleHref(bundle: string): string {
  return `/strategies?bundle=${encodeURIComponent(bundle)}`;
}
