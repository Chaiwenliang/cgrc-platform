/** App 接入页文案与状态辅助 */

import type { AppIntegrationConfig, AppProduct, IntegrationSpecPayload, ManagedApp } from "../api/client";

export const APP_STATUS_LABELS: Record<string, string> = {
  active: "运行中",
  inactive: "停用",
};

export const APP_SCENE_LABELS: Record<string, string> = {
  post: "图文",
  comment: "评论",
  ad: "广告",
  penalty: "处罚申诉",
  content: "内容申诉",
};

export const APP_INTEGRATION_STEPS = [
  {
    step: 1,
    title: "登记内容类型",
    detail: "配置 product_key 与 scene（post/comment/ad）；submit 时 scene 须在已登记范围内。",
  },
  {
    step: 2,
    title: "制定治理标准",
    detail: "标准管理定义裁定方向与业务目标，绑定策略包/队列/场景；不直接驱动机审，供人审对照。",
  },
  {
    step: 3,
    title: "配置词表与策略",
    detail: "词库维护命中词；策略引用词表并配置机审动作、送人审/申诉队列，落实标准方向。",
  },
  {
    step: 4,
    title: "配置队列与模型",
    detail: "队列按 scene/策略包匹配兜底路由；模型配置控制预审/质检（辅助人审或参与机审）。",
  },
  {
    step: 5,
    title: "调用治理 API",
    detail: "业务侧 POST /v1/content/submit，轮询 visibility 直至 governance_status=completed。",
  },
  {
    step: 6,
    title: "运营页面与 Webhook",
    detail: "配置审核/申诉运营页路径；填写 Webhook 接收治理完成、处罚与申诉结果。",
  },
  {
    step: 7,
    title: "完成自检",
    detail: "勾选数据质量自检项，确认 app_id、biz_content_id、user_id 等字段规范。",
  },
] as const;

export const APP_GOVERNANCE_PIPELINE = [
  {
    id: "content_types",
    title: "内容类型",
    detail: "产品 product_key + 场景 scene，决定 submit 可接入的内容形态。",
  },
  {
    id: "standards",
    title: "标准",
    detail: "定义裁定依据与目标，绑定策略包/队列；机审后供人审参考对照。",
    link: "/standards",
    linkLabel: "标准管理",
  },
  {
    id: "wordlists",
    title: "词表",
    detail: "策略可引用词表做批量命中；与手动关键词二选一或组合。",
    link: "/wordlists",
    linkLabel: "词库管理",
  },
  {
    id: "strategies",
    title: "策略",
    detail: "active 策略参与机审：block/review/pass 等，并可指定队列与模型链路。",
    link: "/strategies",
    linkLabel: "策略管理",
  },
  {
    id: "governance",
    title: "机审流水线",
    detail: "submit → 策略匹配 → 模型预审/质检 → 处置或送人审。",
    link: "/models",
    linkLabel: "模型配置",
  },
  {
    id: "review",
    title: "人审逻辑",
    detail: "命中 review 后进人审队列，运营在审核页按参考标准认领裁定。",
    link: "/queues",
    linkLabel: "人审队列配置",
  },
  {
    id: "appeal",
    title: "申诉逻辑",
    detail: "用户申诉先走机审路由，未自动驳回则进入申诉队列人工处理。",
    link: "/queues",
    linkLabel: "申诉队列配置",
  },
] as const;

export const DEFAULT_OPERATOR_CONSOLE = {
  review_path: "/reviews",
  appeal_path: "/appeals",
} as const;

export function formatProductScenes(scenes: string[]): string {
  if (!scenes.length) return "未选场景";
  return scenes.map((s) => APP_SCENE_LABELS[s] ?? s).join("、");
}

export function webhookConfigured(integration?: AppIntegrationConfig | null): boolean {
  return Boolean(integration?.webhook_url?.trim());
}

export function operatorConsoleConfigured(integration?: AppIntegrationConfig | null): boolean {
  const review = integration?.operator_console?.review_path?.trim();
  const appeal = integration?.operator_console?.appeal_path?.trim();
  return Boolean(review && appeal);
}

export function checklistProgress(
  integration?: AppIntegrationConfig | null,
  spec?: IntegrationSpecPayload | null,
): { done: number; total: number } {
  const total = spec?.spec.data_quality?.length ?? 0;
  const done = integration?.checklist_completed?.length ?? 0;
  return { done, total };
}

export function integrationSummaryLines(
  item: ManagedApp,
  spec?: IntegrationSpecPayload | null,
): Array<{ key: string; label: string; ok: boolean }> {
  const { done, total } = checklistProgress(item.integration, spec);
  const events = item.integration?.callback_events?.length ?? 0;
  return [
    {
      key: "products",
      label: `${item.products.filter((p) => p.enabled !== false).length} 个产品 / 内容类型`,
      ok: item.products.some((p) => p.enabled !== false && p.scenes.length > 0),
    },
    {
      key: "console",
      label: operatorConsoleConfigured(item.integration) ? "运营页面已配置" : "运营页面待配置",
      ok: operatorConsoleConfigured(item.integration),
    },
    { key: "webhook", label: webhookConfigured(item.integration) ? "Webhook 已配置" : "Webhook 未配置", ok: webhookConfigured(item.integration) },
    { key: "events", label: `事件订阅 ${events} 项`, ok: events > 0 },
    { key: "checklist", label: total ? `自检 ${done}/${total}` : "自检 —", ok: total > 0 && done >= total },
  ];
}

export function enabledProducts(products: AppProduct[]): AppProduct[] {
  return products.filter((p) => p.enabled !== false);
}
