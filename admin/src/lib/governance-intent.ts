/**
 * 治理意图模型（产品语义，与 DEC-20250604-002 对齐）
 *
 * 目的 → 标准（提炼） → 策略/词表（引申参数与命中约束）
 * → 机审分流（高置信直接处置 / 存疑送人审） → 人审按参考标准裁定
 */

export const GOVERNANCE_INTENT_SUMMARY =
  "治理意图源于业务目的；标准是对目的的总结与提炼；策略与词表承载标准引申出的命中条件与处置参数；机审对高置信 case 直接处置，存疑或规则要求 review 的送人审，人审对照参考标准裁定。";

export const GOVERNANCE_PIPELINE_STEPS = [
  {
    id: "purpose",
    label: "业务目的",
    detail: "为什么要管、管到什么程度（写在标准的目标与预期效果，或策略归属目标中）",
  },
  {
    id: "standard",
    label: "治理标准",
    detail: "对目的的总结与提炼：条文、绑定范围；不直接驱动机审引擎",
  },
  {
    id: "strategy",
    label: "策略与词表",
    detail: "标准引申出的具体参数：命中词/词表、阈值、scope、处置动作、队列与模型模式",
  },
  {
    id: "machine",
    label: "机审分流",
    detail: "高置信不符合 → block/pass 等直接处置；置信不足或存疑 → review 送人审",
  },
  {
    id: "human",
    label: "人审裁定",
    detail: "对照显式绑定的参考标准结案；可选 AI 辅助意见（model_hints）",
  },
] as const;

/** 策略 action 对应的置信分流语义（机审侧） */
export const CONFIDENCE_ROUTING_BY_ACTION: Record<
  string,
  { label: string; hint: string }
> = {
  block: {
    label: "高置信 · 直接拦截",
    hint: "规则/词表命中且策略判定为 block，机审直接结案，不进人审队列",
  },
  pass: {
    label: "高置信 · 直接放行",
    hint: "未命中拦截规则或策略判定放行，机审直接结案",
  },
  review: {
    label: "存疑 · 送人审",
    hint: "策略要求人工复核，或模型/规则置信不足，进入人审队列由审核员对照标准裁定",
  },
  demote: {
    label: "高置信 · 降权处置",
    hint: "机审直接调整曝光层级，一般不进人审",
  },
  fold: {
    label: "高置信 · 折叠处置",
    hint: "机审直接折叠展示，一般不进人审",
  },
  author_only: {
    label: "高置信 · 仅自见",
    hint: "机审直接限制可见范围，一般不进人审",
  },
};

export function confidenceRoutingForAction(action?: string | null): {
  label: string;
  hint: string;
} {
  if (!action) {
    return {
      label: "按策略配置",
      hint: "处置动作决定机审是否直接结案或送人审",
    };
  }
  return (
    CONFIDENCE_ROUTING_BY_ACTION[action] ?? {
      label: `处置 · ${action}`,
      hint: "见策略 disposition.action 与模型 enforce/advisory 配置",
    }
  );
}

export const PAGE_TIPS = {
  standards: "业务目的的标准化表述：写清目标、条文与预期效果，并绑定策略包/队列/场景。标准不驱动机审，但指导策略参数配置与人审裁定。",
  strategies: `依托标准配置机审：策略与词表是标准引申出的命中条件与参数。block/pass 等为高置信直接处置；review 为存疑送人审。选中策略可查看完整链路与关联标准。`,
  wordlists: "词表是策略的命中素材，通常依据内容安全等标准整理关键词；由策略通过 list_key 引用后参与机审。",
  queues: "承接机审 review 动作或申诉路由后的任务；人审员在队列中按参考标准裁定。",
  reviews:
    "送人审表示机审置信不足或策略要求人工复核。审核页「参考标准」来自标准显式绑定，供对照裁定，并非机审命中项。待认领 + 已认领待裁 = 待审合计。",
  appeals:
    "申诉经机审路由后进入队列；人工裁定时对照申诉运营等参考标准。待认领 + 已认领待裁 = 待处理；机审可直接驳回部分申诉。",
} as const;
