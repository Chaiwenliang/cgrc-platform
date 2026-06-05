/** 标准模板与板块配置引导 */

export type StandardRuleSection = {
  key: string;
  title: string;
  placeholder: string;
  required?: boolean;
};

export type StandardTemplate = {
  id: string;
  label: string;
  description: string;
  domain: string;
  category: string;
  titleExample: string;
  related_modules: string[];
  policy_bundle_hint: string;
  requirement_summary: string;
  expected_effect: string;
  effect_metric?: string;
  effect_target?: string;
  linkageSteps: string[];
  ruleSections: StandardRuleSection[];
};

export const STANDARD_LINKAGE_PIPELINE = [
  { id: "purpose", label: "业务目的", detail: "明确为什么要管、预期达到什么效果" },
  { id: "standard", label: "治理标准", detail: "对目的的总结与提炼（本文档）" },
  { id: "wordlist", label: "词库", detail: "标准引申出的命中词/词表素材" },
  { id: "strategy", label: "策略管理", detail: "具体参数：命中条件、处置动作、阈值与队列" },
  { id: "machine", label: "机审分流", detail: "高置信 block/pass 直接处置；存疑 review 送人审" },
  { id: "review", label: "人审队列", detail: "对照参考标准裁定" },
] as const;

export const STANDARD_DOMAIN_GUIDES: Record<
  string,
  { title: string; summary: string; linkageNote: string; modules: string[] }
> = {
  review_ops: {
    title: "人审运营标准",
    summary:
      "标准是对业务目的的提炼：写清怎么判。机审按策略分流——高置信直接处置，存疑送人审；审核员在人审页对照本标准裁定。",
    linkageNote: "创建后请在「责任与设置」填写与策略一致的 policy_bundle，并勾选 reviews / strategies / queues。",
    modules: ["reviews", "strategies", "queues"],
  },
  content_safety: {
    title: "内容安全标准",
    summary: "描述哪些内容必须拦截/限流/送人审。词表与策略承载标准引申出的命中参数；高置信拦截，边界 case 送人审。",
    linkageNote: "建议关联 strategies、wordlists、content 模块，并填写对应策略包。",
    modules: ["strategies", "wordlists", "content"],
  },
  appeal_ops: {
    title: "申诉运营标准",
    summary: "用户申诉后，审核员如何判断申诉是否成立、是否恢复内容。与申诉机审路由（App 接入）配合使用。",
    linkageNote: "建议关联 appeals、strategies、queues，并与申诉队列配置一致。",
    modules: ["appeals", "strategies", "queues"],
  },
};

export const STANDARD_TEMPLATES: StandardTemplate[] = [
  {
    id: "review_decision",
    label: "人审判定标准",
    description: "审核员通过/驳回依据，适用于人审队列日常裁定",
    domain: "review_ops",
    category: "policy",
    titleExample: "社区帖文人审通过标准",
    related_modules: ["reviews", "strategies", "queues"],
    policy_bundle_hint: "与送人审策略一致，如 feed_default",
    requirement_summary: "同人同案，审核结论可解释、可追溯",
    expected_effect: "驳回复核改判率 ≤ 5%",
    effect_metric: "驳回后改判占比",
    effect_target: "≤ 5%",
    linkageSteps: [
      "写清业务目的：什么内容适用、什么情况通过/驳回",
      "词库/策略：标准引申出的命中词与处置参数（review 送人审）",
      "队列配置：机审 review 任务进入哪个人审队列",
      "人审队列：审核员对照本参考标准裁定",
    ],
    ruleSections: [
      {
        key: "scope",
        title: "1. 适用范围",
        placeholder:
          "例：适用于 scene=post 的图文帖；由 feed_default 策略包送人审的内容；不含评论与广告位。",
        required: true,
      },
      {
        key: "pass",
        title: "2. 通过标准",
        placeholder:
          "例：无违禁词命中；疑似误伤且内容价值明确；边界案例经主管确认可放行。",
        required: true,
      },
      {
        key: "reject",
        title: "3. 驳回标准",
        placeholder:
          "例：命中暴力/色情/导流等明确违规；重复发送相似违规内容；驳回须选择理由并填写备注。",
        required: true,
      },
      {
        key: "escalate",
        title: "4. 升级与复审",
        placeholder: "例：拿不准的转交 supervisor 队列；高粉作者先标记再复核。",
        required: false,
      },
    ],
  },
  {
    id: "content_block",
    label: "内容拦截标准",
    description: "哪些内容必须拦截或限制曝光",
    domain: "content_safety",
    category: "policy",
    titleExample: "违规营销内容拦截标准",
    related_modules: ["strategies", "wordlists", "content"],
    policy_bundle_hint: "如 marketing_strict",
    requirement_summary: "降低违规营销内容的公开展示",
    expected_effect: "违规曝光占比下降 20%",
    effect_metric: "违规曝光占比",
    effect_target: "环比下降 20%",
    linkageSteps: [
      "写清：拦截/限流/送人审的边界",
      "词库管理：维护 list_key 词表",
      "策略管理：引用词表并配置处置",
      "内容明细：抽样验证命中效果",
    ],
    ruleSections: [
      {
        key: "scope",
        title: "1. 适用范围",
        placeholder: "例：广告、私信导流、站外链接类内容…",
        required: true,
      },
      {
        key: "rules",
        title: "2. 拦截规则",
        placeholder: "例：含联系方式+营销话术 → block；仅疑似 → review…",
        required: true,
      },
      {
        key: "exception",
        title: "3. 例外与白名单",
        placeholder: "例：官方账号、已认证商家除外…",
        required: false,
      },
    ],
  },
  {
    id: "appeal_handle",
    label: "申诉处理标准",
    description: "申诉成立/不成立的判定依据",
    domain: "appeal_ops",
    category: "procedure",
    titleExample: "内容申诉人工复核标准",
    related_modules: ["appeals", "strategies", "queues"],
    policy_bundle_hint: "与申诉策略包一致",
    requirement_summary: "申诉处理时效与结论一致",
    expected_effect: "有效申诉 48h 内结案率 ≥ 90%",
    effect_metric: "48h 结案率",
    effect_target: "≥ 90%",
    linkageSteps: [
      "写清：什么情况维持原判、什么情况改判",
      "App 接入：申诉机审路由配置",
      "申诉队列：人工处理入口",
      "策略管理：申诉相关策略包",
    ],
    ruleSections: [
      {
        key: "scope",
        title: "1. 适用范围",
        placeholder: "例：用户对内容拦截/限流发起的申诉…",
        required: true,
      },
      {
        key: "uphold",
        title: "2. 维持原判",
        placeholder: "例：申诉理由不充分、与原文违规事实不符…",
        required: true,
      },
      {
        key: "overturn",
        title: "3. 改判通过",
        placeholder: "例：机审误伤、上下文缺失导致误判…",
        required: true,
      },
    ],
  },
  {
    id: "blank",
    label: "空白自定义",
    description: "自行填写全部字段",
    domain: "general",
    category: "policy",
    titleExample: "自定义标准名称",
    related_modules: [],
    policy_bundle_hint: "可选，与策略包 ID 一致便于跳转",
    requirement_summary: "",
    expected_effect: "",
    linkageSteps: ["填写规则正文", "可选关联策略包与模块", "发布版本后在治理链路中使用"],
    ruleSections: [],
  },
];

export function getStandardTemplate(id: string): StandardTemplate {
  return STANDARD_TEMPLATES.find((t) => t.id === id) ?? STANDARD_TEMPLATES[STANDARD_TEMPLATES.length - 1];
}

export function getDomainGuide(domain: string) {
  return (
    STANDARD_DOMAIN_GUIDES[domain] ?? {
      title: "通用标准",
      summary: "治理标准用于沉淀规则与判定依据，可关联策略包与中台模块便于跳转配置。",
      linkageNote: "创建后在详情「责任与设置」中填写 policy_bundle 与关联模块。",
      modules: ["strategies"],
    }
  );
}

export function composeRuleContent(sections: StandardRuleSection[], values: Record<string, string>): string {
  if (!sections.length) return (values._freeform ?? "").trim();
  return sections
    .map((s) => {
      const body = (values[s.key] ?? "").trim();
      if (!body) return "";
      return `## ${s.title.replace(/^\d+\.\s*/, "")}\n${body}`;
    })
    .filter(Boolean)
    .join("\n\n");
}

export function validateRuleSections(sections: StandardRuleSection[], values: Record<string, string>): string | null {
  for (const s of sections) {
    if (s.required && !(values[s.key] ?? "").trim()) {
      return `请填写「${s.title}」`;
    }
  }
  if (sections.length === 0 && !(values._freeform ?? "").trim()) {
    return "请填写规则正文";
  }
  return null;
}

export function emptySectionValues(sections: StandardRuleSection[]): Record<string, string> {
  const out: Record<string, string> = { _freeform: "" };
  for (const s of sections) out[s.key] = "";
  return out;
}
