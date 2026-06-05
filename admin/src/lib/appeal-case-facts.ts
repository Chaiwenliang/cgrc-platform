/** 申诉工作台：Case 事实格式化 */

import type { AppealContextSnapshot } from "./appeal-console";

export function fmtAppealTime(value?: string | null): string {
  if (!value) return "—";
  return value.slice(0, 19).replace("T", " ");
}

export function appealTypeLabel(type?: string | null): string {
  if (type === "penalty") return "处罚申诉";
  if (type === "content") return "内容申诉";
  return type ?? "申诉";
}

export function machineRouteLabel(route?: string | null): string {
  if (route === "auto_reject") return "机审驳回";
  if (route === "pending_human") return "待人审";
  if (route === "auto_approve") return "机审通过";
  return route ?? "—";
}

export function buildAppealWhyHumanHeadline(snapshot: AppealContextSnapshot | null, item: {
  machine_route?: string | null;
  machine_recommendation?: string | null;
}): { headline: string; steps: string[] } {
  const route = item.machine_route ?? snapshot?.machine_route;
  const rec = item.machine_recommendation ?? snapshot?.machine_recommendation;
  if (route === "auto_reject") {
    return {
      headline: "机审已驳回，本条申诉仍进入人工复核队列",
      steps: [
        "用户针对处罚/内容结论提交申诉",
        "机审路由判定为自动驳回，但业务配置保留人工复核入口",
        "请对照参考标准与申诉理由，决定是否改判",
      ],
    };
  }
  if (rec === "reject") {
    return {
      headline: "机审建议驳回，需你人工确认是否维持原处置",
      steps: ["用户提交申诉并说明理由", "机审给出驳回建议，置信度不足以自动结案", "请核对原处置与申诉材料后裁定"],
    };
  }
  if (rec === "approve") {
    return {
      headline: "机审建议批准，仍需人工确认是否撤销原处置",
      steps: ["用户提交申诉并说明理由", "机审倾向批准，但策略要求人工复核", "请确认是否恢复用户权益或内容可见性"],
    };
  }
  return {
    headline: "申诉已进入人工处理队列，需你裁定是否支持用户诉求",
    steps: ["用户提交申诉", "系统未能自动结案", "请对照标准与目标对象（处罚/内容）后裁定"],
  };
}
