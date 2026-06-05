const API_BASE = "/v1";

let operatorId = "";

export function setApiOperator(id: string) {
  operatorId = id;
}

function adminHeaders(extra?: HeadersInit): HeadersInit {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (operatorId) h["X-Operator-Id"] = operatorId;
  return { ...h, ...(extra as Record<string, string> | undefined) };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const body = await resp.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      /* ignore */
    }
    throw new Error(`${resp.status}: ${detail}`);
  }
  if (resp.status === 204) return undefined as T;
  return resp.json() as Promise<T>;
}

async function adminRequest<T>(path: string, init?: RequestInit): Promise<T> {
  return request<T>(path, { ...init, headers: adminHeaders(init?.headers) });
}

export type PermissionFlags = Record<string, boolean>;

export type AuditLogItem = {
  id: string;
  app_id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  operator_id: string;
  operator_name?: string;
  summary?: string;
  detail: Record<string, unknown>;
  created_at?: string;
};

export type QueueConfig = {
  id: string;
  app_id: string;
  queue_key: string;
  display_name: string;
  queue_kind: string;
  description?: string;
  match_scenes: string[];
  match_policy_bundles: string[];
  match_statuses: string[];
  priority: number;
  enabled: boolean;
};

export type StrategyTemplate = {
  template_key: string;
  domain: string;
  name: string;
  description: string;
  config: Record<string, unknown>;
};

export type StrategyBuilderOptions = {
  match_fields: Array<{ key: string; label: string }>;
  match_sources: Array<{ key: string; label: string }>;
  content_actions: Array<{ key: string; label: string; hint?: string; supports_notify?: boolean }>;
  priority_tiers?: Array<{ tier: string; label: string; priority: number; hint?: string }>;
  threshold_fields?: Array<{ key: string; label: string; field: string }>;
  notify_templates?: Array<{ key: string; label: string }>;
};

export type StrategyImpactItem = {
  strategy_id: string;
  name: string;
  bundle: string;
  status: string;
  version: number;
  rule_ids: string[];
  hit_count: number;
  by_decision: Record<string, number>;
  by_visibility: Record<string, number>;
  by_rule: Record<string, number>;
  drilldown: string;
};

export type StrategyImpactDetail = StrategyImpactItem & {
  app_id: string;
};

export type StrategyImpactList = {
  app_id: string;
  total_strategies: number;
  total_hits: number;
  items: StrategyImpactItem[];
};

export type StrategyScopeInput = {
  product_keys?: string[];
  scenes?: string[];
};

export type StrategyDispositionInput = {
  review_queue_key?: string;
  appeal_queue_key?: string;
  qc_mode?: string;
};

export type StrategyModelPipelineInput = {
  content_pre_review?: { mode?: string; attach_to_human?: boolean };
  content_qc?: { mode?: string };
  appeal_pre_review?: { mode?: string; attach_to_human?: boolean };
  appeal_qc?: { mode?: string };
};

export type StrategyBuildConfigBody = {
  action: string;
  priority?: number;
  priority_tier?: string;
  rule_id?: string;
  field?: string;
  keywords?: string[];
  wordlist_key?: string;
  likes_threshold?: number;
  reports_threshold?: number;
  notify_private_message?: boolean;
  notify_template_key?: string;
  notify_message?: string;
  scope?: StrategyScopeInput;
  rule_scope?: StrategyScopeInput;
  disposition?: StrategyDispositionInput;
  model_pipeline?: StrategyModelPipelineInput;
};

export type StrategySchemaCatalog = {
  schema_version: number;
  scope_fields: Array<{ key: string; label: string; hint: string }>;
  model_slots: Array<{ key: string; label: string; pipeline: string }>;
  model_modes: Array<{ key: string; label: string }>;
  qc_modes: Array<{ key: string; label: string }>;
  disposition_actions: string[];
};

export type WordlistItem = {
  id: string;
  app_id: string;
  list_key: string;
  display_name: string;
  description?: string;
  words: string[];
  enabled: boolean;
  created_at?: string;
  updated_at?: string;
};

export type WordlistDrillItem = {
  id: string;
  list_key: string;
  display_name: string;
  word_count: number;
  enabled: boolean;
  strategy_refs: string[];
  description?: string;
  updated_at?: string;
};

export type WordlistDrilldown = {
  app_id: string;
  total: number;
  enabled: number;
  total_words: number;
  referenced: number;
  by_list_key: BreakdownBlock;
  items: WordlistDrillItem[];
};

export type StandardMeeting = {
  id?: string;
  title: string;
  held_at?: string;
  attendees?: string[];
  minutes_link?: string;
  minutes_excerpt?: string;
  confirmed_by?: string;
  confirmed_at?: string;
};

export type StandardRequirement = {
  id?: string;
  ref_code?: string;
  title: string;
  description?: string;
  effect_metric?: string;
  effect_target?: string;
  effect_actual?: string;
  verification_method?: string;
  status?: string;
};

export type StandardVersion = {
  id: string;
  standard_id: string;
  version_no: number;
  version_label: string;
  status: string;
  effective_from?: string;
  effective_to?: string;
  change_summary?: string;
  rule_content?: string;
  requirement_summary?: string;
  expected_effect?: string;
  actual_effect_notes?: string;
  meetings: StandardMeeting[];
  requirements: StandardRequirement[];
  confirmed_by?: string;
  confirmed_at?: string;
  created_by?: string;
  approved_by?: string;
  approved_at?: string;
  created_at?: string;
  updated_at?: string;
};

export type GovernanceStandardListItem = {
  id: string;
  app_id: string;
  standard_key: string;
  title: string;
  domain: string;
  category: string;
  status: string;
  owner_id?: string;
  owner_name?: string;
  business_owner?: string;
  business_contacts: string[];
  policy_bundle?: string;
  successor_standard_key?: string;
  related_modules: string[];
  bound_queue_keys?: string[];
  bound_scenes?: string[];
  tags: string[];
  next_review_date?: string;
  current_version_no: number;
  active_version?: StandardVersion;
  created_at?: string;
  updated_at?: string;
};

export type GovernanceStandardDetail = GovernanceStandardListItem & {
  versions: StandardVersion[];
};

export type IntegrationApiRow = {
  method: string;
  path: string;
  required_fields?: string[];
  notes?: string;
  query?: string[];
};

export type IntegrationSpecPayload = {
  spec: {
    version: string;
    title: string;
    content_apis: IntegrationApiRow[];
    user_apis: IntegrationApiRow[];
    webhook: { recommended_events: string[]; retry?: string };
    data_quality: string[];
    required_headers?: Array<{ name: string; value?: string; description?: string; required?: boolean }>;
  };
  default_config: Record<string, unknown>;
};

export type OperatorProfile = {
  reviewer_id: string;
  display_name: string;
  role: string;
  app_ids: string[];
  permissions: string[];
  permission_flags: PermissionFlags;
};

export type PermissionCatalogItem = {
  key: string;
  label: string;
  group: string;
};

export type AppProduct = {
  product_key: string;
  display_name: string;
  scenes: string[];
  enabled: boolean;
};

export type BreakdownBlock = {
  counts: Record<string, number>;
  percentages: Record<string, number>;
  total: number;
};

export type DashboardSummary = {
  app_id: string;
  content: {
    total: number;
    by_decision: BreakdownBlock;
    by_visibility: BreakdownBlock;
    by_scene: BreakdownBlock;
    by_governance_status: BreakdownBlock;
    by_exposure_tier: BreakdownBlock;
  };
  reviews: {
    total: number;
    pending: number;
    in_progress: number;
    awaiting: number;
    by_status: Record<string, number>;
  };
  appeals: {
    total: number;
    pending_human: number;
    unclaimed?: number;
    claimed?: number;
    awaiting?: number;
    awaiting_human?: number;
    machine_rejected: number;
    human_completed: number;
    by_status: Record<string, number>;
    by_machine_route?: Record<string, number>;
  };
  penalties: { total: number; active: number; by_action: Record<string, number> };
  webhooks: { total_deliveries: number; failed: number; by_status: Record<string, number> };
  strategies: { total: number; active: number; by_status: Record<string, number> };
  registration: { total_events: number; by_decision?: BreakdownBlock };
  wordlists: {
    total: number;
    enabled: number;
    total_words: number;
    referenced: number;
    by_list_key: BreakdownBlock;
  };
};

export type WebhookDeliveryItem = {
  id: string;
  event_type: string;
  status: string;
  attempts: number;
  last_error?: string;
  subscription_id?: string;
  created_at?: string;
};

export type RegistrationEventItem = {
  id: string;
  user_id: string;
  decision?: string;
  ip?: string;
  channel?: string;
  created_at?: string;
};

export type ContentDrillItem = {
  content_id: string;
  biz_content_id: string;
  scene: string;
  author_user_id: string;
  trace_id?: string;
  governance_decision?: string;
  governance_status?: string;
  public_visibility?: string;
  exposure_tier?: string;
  exposure_weight?: number;
  hit_rule_id?: string;
  policy_bundle?: string;
  strategy_id?: string;
  strategy_name?: string;
  text_preview?: string;
  created_at?: string;
  updated_at?: string;
};

export type ContentTraceTimelineItem = {
  at?: string;
  kind: string;
  title: string;
  detail: Record<string, unknown>;
};

export type ContentTracePayload = {
  app_id: string;
  content: Record<string, unknown>;
  reviews: Record<string, unknown>[];
  appeals: Record<string, unknown>[];
  webhook_deliveries: Record<string, unknown>[];
  audit_logs: AuditLogItem[];
  timeline: ContentTraceTimelineItem[];
};

export type AppealMachineReviewConfig = {
  enabled: boolean;
  auto_reject_confidence: number;
  min_reason_length: number;
  reject_keywords: string[];
  short_reason_route: "reject" | "human";
};

export type OperatorConsoleConfig = {
  review_path?: string;
  appeal_path?: string;
};

export type AppIntegrationConfig = {
  api_base_url: string;
  webhook_url: string;
  webhook_secret: string;
  callback_events: string[];
  checklist_completed: string[];
  appeal_machine_review?: AppealMachineReviewConfig;
  operator_console?: OperatorConsoleConfig;
};

export type ManagedApp = {
  id: string;
  app_key: string;
  display_name: string;
  description?: string;
  status: string;
  products: AppProduct[];
  integration: AppIntegrationConfig;
  owner_reviewer_id?: string;
};

export type ReviewerAccount = {
  id: string;
  reviewer_id: string;
  display_name: string;
  role: string;
  app_ids: string[];
  permissions: string[];
  queue_keys: string[];
  status: string;
};

export type ModelHintsPayload = {
  steps?: Array<{
    slot?: string;
    label?: string;
    recommendation?: string;
    confidence?: number;
    reason?: string;
    mode?: string;
    applied_decision?: string | null;
  }>;
};

export type ReviewContentSnapshot = {
  text?: string;
  text_preview?: string;
  images?: string[];
  metadata?: Record<string, unknown>;
  model_steps?: Array<Record<string, unknown>>;
  parent_context?: {
    scene?: string;
    biz_content_id?: string;
    content_id?: string;
    text_preview?: string;
    author_user_id?: string;
  };
  author_user_id?: string;
  biz_content_id?: string;
  governance_decision?: string;
  public_visibility?: string;
  governance_resolution?: unknown;
};

export type ReviewItem = {
  id: string;
  content_id: string;
  app_id: string;
  scene: string;
  status: string;
  hit_rule_id?: string;
  policy_bundle?: string;
  queue_key?: string;
  model_hints?: ModelHintsPayload | null;
  assignee_id?: string;
  reviewer_note?: string;
  created_at?: string;
  updated_at?: string;
  content_snapshot?: ReviewContentSnapshot | null;
};

export type ReviewQueueOverviewItem = {
  queue_id: string;
  queue_key: string;
  display_name: string;
  description?: string;
  enabled: boolean;
  priority: number;
  total: number;
  pending: number;
  in_progress: number;
  awaiting: number;
  completed: number;
  approved: number;
  rejected: number;
  by_status: Record<string, number>;
};

export type ReviewQueueTaskList = {
  app_id: string;
  queue: { id: string; queue_key: string; display_name: string; description?: string };
  stats: {
    total: number;
    pending: number;
    in_progress: number;
    awaiting: number;
    completed: number;
    approved: number;
    rejected: number;
    by_status: Record<string, number>;
  };
  filters: { status?: string | null; created_from?: string | null; created_to?: string | null };
  total: number;
  items: ReviewItem[];
};

export type AppealItem = {
  id: string;
  app_id: string;
  user_id: string;
  appeal_type: string;
  target_id: string;
  reason: string;
  status: string;
  machine_route?: string;
  machine_recommendation?: string;
  machine_confidence?: number;
  queue_key?: string;
  policy_bundle?: string;
  model_hints?: ModelHintsPayload | null;
  assignee_id?: string;
  reviewer_note?: string | null;
  appeal_snapshot?: Record<string, unknown> | null;
  created_at?: string;
  updated_at?: string;
};

export type AppealQueueOverviewItem = {
  queue_id: string;
  queue_key: string;
  display_name: string;
  description?: string;
  enabled: boolean;
  priority: number;
  total: number;
  pending_human: number;
  unclaimed?: number;
  claimed?: number;
  in_progress?: number;
  awaiting: number;
  approved: number;
  rejected: number;
  auto_rejected: number;
  completed: number;
  by_status: Record<string, number>;
};

export type AppealQueueTaskList = {
  app_id: string;
  queue: { id: string; queue_key: string; display_name: string; description?: string };
  stats: {
    total: number;
    pending_human: number;
    unclaimed?: number;
    claimed?: number;
    awaiting: number;
    approved: number;
    rejected: number;
    auto_rejected: number;
    completed: number;
    by_status: Record<string, number>;
  };
  filters: { status?: string | null; created_from?: string | null; created_to?: string | null };
  total: number;
  items: AppealItem[];
};

export type StrategyItem = {
  id: string;
  app_id: string;
  domain: string;
  bundle: string;
  name: string;
  description?: string;
  owner_id?: string;
  owner_name?: string;
  business_owner?: string;
  goal_summary?: string;
  expected_effect?: string;
  version: number;
  status: string;
  config: Record<string, unknown>;
};

export type StrategyVersionItem = {
  id: string;
  strategy_id: string;
  version_no: number;
  change_summary?: string;
  config: Record<string, unknown>;
  created_by?: string;
  created_at?: string;
};

export const api = {
  me: () => adminRequest<OperatorProfile>("/admin/me"),
  permissionsCatalog: () => request<{ items: PermissionCatalogItem[] }>("/admin/permissions/catalog"),
  dashboard: (appId: string) => request<DashboardSummary>(`/dashboard/summary?app_id=${encodeURIComponent(appId)}`),
  dashboardActivity: (appId: string) =>
    request<{ app_id: string; items: AuditLogItem[] }>(`/dashboard/activity?app_id=${encodeURIComponent(appId)}`),
  webhookDrilldown: (appId: string, status?: string) => {
    const q = new URLSearchParams({ app_id: appId, limit: "100" });
    if (status) q.set("status", status);
    return request<{ app_id: string; total: number; items: WebhookDeliveryItem[] }>(`/dashboard/webhooks?${q}`);
  },
  registrationDrilldown: (appId: string) =>
    request<{ app_id: string; total: number; items: RegistrationEventItem[]; by_decision: BreakdownBlock }>(
      `/dashboard/registrations?app_id=${encodeURIComponent(appId)}&limit=100`,
    ),
  wordlistDrilldown: (appId: string) =>
    request<WordlistDrilldown>(`/dashboard/wordlists?app_id=${encodeURIComponent(appId)}&limit=100`),
  retryWebhookDelivery: (id: string) => request(`/webhooks/deliveries/${id}/retry`, { method: "POST" }),
  auditLogs: (
    appId: string,
    params: {
      entity_type?: string;
      entity_id?: string;
      action?: string;
      operator_id?: string;
      q?: string;
    } = {},
  ) => {
    const q = new URLSearchParams({ app_id: appId, limit: "100" });
    if (params.entity_type) q.set("entity_type", params.entity_type);
    if (params.entity_id) q.set("entity_id", params.entity_id);
    if (params.action) q.set("action", params.action);
    if (params.operator_id) q.set("operator_id", params.operator_id);
    if (params.q) q.set("q", params.q);
    return adminRequest<{ items: AuditLogItem[]; total: number }>(`/admin/audit-logs?${q}`);
  },
  integrationSpec: () => adminRequest<IntegrationSpecPayload>("/admin/integration-spec"),
  listQueues: (appId: string, queueKind?: string) => {
    const q = new URLSearchParams({ app_id: appId });
    if (queueKind) q.set("queue_kind", queueKind);
    return adminRequest<{ items: QueueConfig[] }>(`/admin/queues?${q}`);
  },
  seedDemoQueues: (appId: string) =>
    adminRequest<{ app_id: string; created: number }>(`/admin/queues/seed-demo?app_id=${encodeURIComponent(appId)}`, {
      method: "POST",
    }),
  seedDemoReviewQueues: (appId: string) =>
    adminRequest<{ app_id: string; created: number; queue_keys: string[] }>(
      `/admin/queues/seed-demo-review?app_id=${encodeURIComponent(appId)}`,
      { method: "POST" },
    ),
  createQueue: (body: {
    app_id: string;
    queue_key: string;
    display_name: string;
    queue_kind: string;
    description?: string;
    match_scenes?: string[];
    match_policy_bundles?: string[];
    match_statuses?: string[];
    priority?: number;
    enabled?: boolean;
  }) => adminRequest<QueueConfig>("/admin/queues", { method: "POST", body: JSON.stringify(body) }),
  updateQueue: (
    id: string,
    body: {
      display_name?: string;
      description?: string;
      match_scenes?: string[];
      match_policy_bundles?: string[];
      match_statuses?: string[];
      priority?: number;
      enabled?: boolean;
    },
  ) => adminRequest<QueueConfig>(`/admin/queues/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteQueue: (id: string) => adminRequest(`/admin/queues/${id}`, { method: "DELETE" }),
  contentDrilldown: (appId: string, params: Record<string, string | undefined> = {}) => {
    const q = new URLSearchParams({ app_id: appId, limit: "100" });
    for (const [k, v] of Object.entries(params)) {
      if (v) q.set(k, v);
    }
    return request<{ total: number; items: ContentDrillItem[]; filters: Record<string, string | null> }>(
      `/dashboard/content?${q}`,
    );
  },
  downloadContentCsv: async (appId: string, params: Record<string, string | undefined> = {}) => {
    const q = new URLSearchParams({ app_id: appId, limit: "2000" });
    for (const [k, v] of Object.entries(params)) {
      if (v) q.set(k, v);
    }
    const resp = await fetch(`${API_BASE}/dashboard/content/export?${q}`);
    if (!resp.ok) {
      let detail = resp.statusText;
      try {
        const body = await resp.json();
        detail = body.detail ?? JSON.stringify(body);
      } catch {
        /* ignore */
      }
      throw new Error(`${resp.status}: ${detail}`);
    }
    return resp.blob();
  },
  contentTrace: (appId: string, contentId: string) =>
    request<ContentTracePayload>(
      `/dashboard/content/${encodeURIComponent(contentId)}/trace?app_id=${encodeURIComponent(appId)}`,
    ),
  patchContentGovernance: (
    contentId: string,
    body: {
      app_id: string;
      governance_decision?: string;
      public_visibility?: string;
      exposure_tier?: string;
      note?: string;
    },
  ) =>
    adminRequest<{ content: Record<string, unknown> }>(
      `/admin/content/${encodeURIComponent(contentId)}/governance`,
      { method: "PATCH", body: JSON.stringify(body) },
    ),
  listApps: () => adminRequest<{ items: ManagedApp[] }>("/admin/apps"),
  createApp: (body: {
    app_key: string;
    display_name: string;
    description?: string;
    products: AppProduct[];
    integration?: Partial<AppIntegrationConfig>;
  }) => adminRequest<ManagedApp>("/admin/apps", { method: "POST", body: JSON.stringify(body) }),
  updateApp: (
    id: string,
    body: {
      display_name?: string;
      description?: string;
      products?: AppProduct[];
      integration?: Partial<AppIntegrationConfig>;
    },
  ) => adminRequest<ManagedApp>(`/admin/apps/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteApp: (id: string) => adminRequest(`/admin/apps/${id}`, { method: "DELETE" }),
  listReviewers: (appId?: string) => {
    const q = appId ? `?app_id=${encodeURIComponent(appId)}` : "";
    return adminRequest<{ items: ReviewerAccount[] }>(`/admin/reviewers${q}`);
  },
  createReviewer: (body: {
    reviewer_id: string;
    display_name: string;
    role?: string;
    app_ids: string[];
    permissions?: string[];
    queue_keys?: string[];
  }) => adminRequest<ReviewerAccount>("/admin/reviewers", { method: "POST", body: JSON.stringify(body) }),
  batchReviewers: (
    items: Array<{
      reviewer_id: string;
      display_name: string;
      role?: string;
      app_ids: string[];
      permissions?: string[];
      queue_keys?: string[];
    }>,
    replace = false,
  ) =>
    adminRequest<{ created: number; updated: number; skipped: number }>("/admin/reviewers/batch", {
      method: "POST",
      body: JSON.stringify({ items, replace_existing: replace }),
    }),
  deleteReviewer: (id: string) => adminRequest(`/admin/reviewers/${id}`, { method: "DELETE" }),
  reviewQueuesOverview: (
    appId: string,
    params: { created_from?: string; created_to?: string } = {},
  ) => {
    const q = new URLSearchParams({ app_id: appId });
    if (params.created_from) q.set("created_from", params.created_from);
    if (params.created_to) q.set("created_to", params.created_to);
    return request<{
      app_id: string;
      summary: { queue_count: number; total_tasks: number; awaiting: number; completed: number };
      items: ReviewQueueOverviewItem[];
    }>(`/reviews/queues/overview?${q}`);
  },
  listReviews: (
    appId: string,
    params: {
      status?: string;
      queue_key?: string;
      created_from?: string;
      created_to?: string;
      limit?: number;
    } = {},
  ) => {
    const q = new URLSearchParams({ app_id: appId, limit: String(params.limit ?? 100) });
    if (params.status) q.set("status", params.status);
    if (params.queue_key) q.set("queue_key", params.queue_key);
    if (params.created_from) q.set("created_from", params.created_from);
    if (params.created_to) q.set("created_to", params.created_to);
    return request<ReviewQueueTaskList | { items: ReviewItem[]; total?: number }>(`/reviews?${q}`);
  },
  fetchQueueNextReview: (
    appId: string,
    queueKey: string,
    reviewerId: string,
    params: { excludeReviewId?: string; autoClaim?: boolean } = {},
  ) => {
    const q = new URLSearchParams({
      app_id: appId,
      reviewer_id: reviewerId,
      auto_claim: params.autoClaim === false ? "false" : "true",
    });
    if (params.excludeReviewId) q.set("exclude_review_id", params.excludeReviewId);
    return request<{
      app_id: string;
      queue: { id?: string; queue_key: string; display_name: string; description?: string };
      stats: { awaiting: number; pending: number; in_progress: number; total?: number };
      task: ReviewItem | null;
      claimed?: boolean;
      message?: string;
    }>(`/reviews/queues/${encodeURIComponent(queueKey)}/next?${q}`);
  },
  getReview: (id: string) => request<ReviewItem>(`/reviews/${encodeURIComponent(id)}`),
  claimReview: (id: string, reviewerId: string) =>
    request<ReviewItem>(`/reviews/${id}/claim`, { method: "POST", body: JSON.stringify({ reviewer_id: reviewerId }) }),
  decideReview: (id: string, reviewerId: string, decision: "approve" | "reject", note?: string) =>
    request(`/reviews/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ reviewer_id: reviewerId, decision, note }),
    }),
  appealQueuesOverview: (
    appId: string,
    params: { created_from?: string; created_to?: string } = {},
  ) => {
    const q = new URLSearchParams({ app_id: appId });
    if (params.created_from) q.set("created_from", params.created_from);
    if (params.created_to) q.set("created_to", params.created_to);
    return request<{
      app_id: string;
      summary: { queue_count: number; total_tasks: number; awaiting: number; completed: number };
      items: AppealQueueOverviewItem[];
    }>(`/appeals/queues/overview?${q}`);
  },
  listAppeals: (
    appId: string,
    params: {
      status?: string;
      queue_key?: string;
      created_from?: string;
      created_to?: string;
      limit?: number;
    } = {},
  ) => {
    const q = new URLSearchParams({ app_id: appId, limit: String(params.limit ?? 100) });
    if (params.status) q.set("status", params.status);
    if (params.queue_key) q.set("queue_key", params.queue_key);
    if (params.created_from) q.set("created_from", params.created_from);
    if (params.created_to) q.set("created_to", params.created_to);
    return request<AppealQueueTaskList | { items: AppealItem[]; total?: number }>(`/appeals?${q}`);
  },
  fetchQueueNextAppeal: (
    appId: string,
    queueKey: string,
    reviewerId: string,
    params: { excludeAppealId?: string; autoClaim?: boolean } = {},
  ) => {
    const q = new URLSearchParams({
      app_id: appId,
      reviewer_id: reviewerId,
      auto_claim: params.autoClaim === false ? "false" : "true",
    });
    if (params.excludeAppealId) q.set("exclude_appeal_id", params.excludeAppealId);
    return request<{
      app_id: string;
      queue: { id?: string; queue_key: string; display_name: string; description?: string };
      stats: { awaiting: number; pending_human?: number; claimed?: number; total?: number };
      task: AppealItem | null;
      claimed?: boolean;
      message?: string;
    }>(`/appeals/queues/${encodeURIComponent(queueKey)}/next?${q}`);
  },
  getAppeal: (id: string) => request<AppealItem>(`/appeals/${encodeURIComponent(id)}`),
  claimAppeal: (id: string, reviewerId: string) =>
    request<AppealItem>(`/appeals/${id}/claim`, { method: "POST", body: JSON.stringify({ reviewer_id: reviewerId }) }),
  decideAppeal: (id: string, reviewerId: string, decision: "approve" | "reject", note?: string) =>
    request(`/appeals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ reviewer_id: reviewerId, decision, note }),
    }),
  listStrategies: (appId: string) =>
    request<{ items: StrategyItem[] }>(`/strategies?app_id=${encodeURIComponent(appId)}`),
  strategySchema: () => request<StrategySchemaCatalog>("/strategies/schema"),
  strategyTemplates: () =>
    request<{
      items: StrategyTemplate[];
      disposal_actions: Array<{ key: string; label: string }>;
      builder_options: StrategyBuilderOptions;
      schema?: StrategySchemaCatalog;
    }>("/strategies/templates"),
  buildStrategyConfig: (body: StrategyBuildConfigBody) =>
    request<{ config: Record<string, unknown> }>("/strategies/build-config", { method: "POST", body: JSON.stringify(body) }),
  strategyImpactList: (appId: string) =>
    request<StrategyImpactList>(`/dashboard/strategies?app_id=${encodeURIComponent(appId)}`),
  strategyImpact: (appId: string, strategyId: string) =>
    request<StrategyImpactDetail>(
      `/strategies/${encodeURIComponent(strategyId)}/impact?app_id=${encodeURIComponent(appId)}`,
    ),
  listWordlists: (appId: string) =>
    adminRequest<{ items: WordlistItem[] }>(`/admin/wordlists?app_id=${encodeURIComponent(appId)}`),
  createWordlist: (body: {
    app_id: string;
    list_key: string;
    display_name: string;
    description?: string;
    words: string[];
    enabled?: boolean;
  }) => adminRequest<WordlistItem>("/admin/wordlists", { method: "POST", body: JSON.stringify(body) }),
  updateWordlist: (
    id: string,
    body: { display_name?: string; description?: string; words?: string[]; enabled?: boolean },
  ) => adminRequest<WordlistItem>(`/admin/wordlists/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteWordlist: (id: string) => adminRequest(`/admin/wordlists/${id}`, { method: "DELETE" }),
  seedDemoWordlists: (appId: string) =>
    adminRequest<{ app_id: string; created: number; list_keys: string[] }>(
      `/admin/wordlists/seed-demo?app_id=${encodeURIComponent(appId)}`,
      { method: "POST" },
    ),
  createStrategy: (body: {
    app_id: string;
    domain: string;
    bundle: string;
    name: string;
    description?: string;
    owner_name?: string;
    business_owner?: string;
    goal_summary?: string;
    expected_effect?: string;
    config: Record<string, unknown>;
  }) => adminRequest<StrategyItem>("/strategies", { method: "POST", body: JSON.stringify(body) }),
  updateStrategy: (
    id: string,
    body: {
      name?: string;
      description?: string;
      owner_name?: string;
      business_owner?: string;
      goal_summary?: string;
      expected_effect?: string;
      config?: Record<string, unknown>;
      bump_version?: boolean;
      change_summary?: string;
    },
  ) => adminRequest<StrategyItem>(`/strategies/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  getStrategy: (id: string) => adminRequest<StrategyItem>(`/strategies/${id}`),
  listStrategyVersions: (id: string) =>
    adminRequest<{ items: StrategyVersionItem[]; total: number }>(`/strategies/${id}/versions`),
  strategyActivity: (id: string, limit = 50) =>
    adminRequest<{ items: AuditLogItem[]; total: number }>(`/strategies/${id}/activity?limit=${limit}`),
  seedDemoStrategies: (appId: string) =>
    adminRequest<{ app_id: string; created: number; names: string[] }>(
      `/admin/strategies/seed-demo?app_id=${encodeURIComponent(appId)}`,
      { method: "POST" },
    ),
  activateStrategy: (id: string) => adminRequest<StrategyItem>(`/strategies/${id}/activate`, { method: "POST" }),
  deactivateStrategy: (id: string) => adminRequest<StrategyItem>(`/strategies/${id}/deactivate`, { method: "POST" }),
  deleteStrategy: (id: string) => adminRequest(`/strategies/${id}`, { method: "DELETE" }),
  listStandards: (
    appId: string,
    params: {
      q?: string;
      domain?: string;
      status?: string;
      business_owner?: string;
      owner_id?: string;
      tag?: string;
    } = {},
  ) => {
    const q = new URLSearchParams({ app_id: appId });
    for (const [k, v] of Object.entries(params)) {
      if (v) q.set(k, v);
    }
    return adminRequest<{ items: GovernanceStandardListItem[]; total: number }>(`/admin/standards?${q}`);
  },
  getStandard: (id: string) => adminRequest<GovernanceStandardDetail>(`/admin/standards/${id}`),
  createStandard: (body: {
    app_id: string;
    standard_key: string;
    title: string;
    domain?: string;
    category?: string;
    owner_id?: string;
    owner_name?: string;
    business_owner?: string;
    business_contacts?: string[];
    policy_bundle?: string;
    bound_queue_keys?: string[];
    bound_scenes?: string[];
    related_modules?: string[];
    tags?: string[];
    next_review_date?: string;
    version_label?: string;
    change_summary?: string;
    rule_content?: string;
    requirement_summary?: string;
    expected_effect?: string;
    effective_from?: string;
    meetings?: StandardMeeting[];
    requirements?: StandardRequirement[];
  }) => adminRequest<GovernanceStandardDetail>("/admin/standards", { method: "POST", body: JSON.stringify(body) }),
  updateStandard: (
    id: string,
    body: Partial<{
      title: string;
      domain: string;
      category: string;
      status: string;
      owner_id: string;
      owner_name: string;
      business_owner: string;
      business_contacts: string[];
      policy_bundle: string;
      successor_standard_key: string;
      related_modules: string[];
      bound_queue_keys: string[];
      bound_scenes: string[];
      tags: string[];
      next_review_date: string;
    }>,
  ) => adminRequest<GovernanceStandardDetail>(`/admin/standards/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  createStandardVersion: (
    id: string,
    body: {
      version_label?: string;
      change_summary?: string;
      rule_content?: string;
      requirement_summary?: string;
      expected_effect?: string;
      effective_from?: string;
      copy_from_version_no?: number;
      meetings?: StandardMeeting[];
      requirements?: StandardRequirement[];
    },
  ) => adminRequest<StandardVersion>(`/admin/standards/${id}/versions`, { method: "POST", body: JSON.stringify(body) }),
  updateStandardVersion: (
    id: string,
    versionNo: number,
    body: Partial<{
      version_label: string;
      status: string;
      change_summary: string;
      rule_content: string;
      requirement_summary: string;
      expected_effect: string;
      actual_effect_notes: string;
      effective_from: string;
      effective_to: string;
      meetings: StandardMeeting[];
      requirements: StandardRequirement[];
      confirmed_by: string;
    }>,
  ) =>
    adminRequest<StandardVersion>(`/admin/standards/${id}/versions/${versionNo}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  activateStandardVersion: (id: string, versionNo: number, body: { effective_from?: string } = {}) =>
    adminRequest<GovernanceStandardDetail>(`/admin/standards/${id}/versions/${versionNo}/activate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  submitStandardVersion: (id: string, versionNo: number) =>
    adminRequest<GovernanceStandardDetail>(`/admin/standards/${id}/versions/${versionNo}/submit`, {
      method: "POST",
    }),
  listStandardsReviewDue: (appId: string, withinDays = 30) =>
    adminRequest<{
      items: Array<GovernanceStandardListItem & { days_until_review?: number; review_overdue?: boolean }>;
      total: number;
      within_days: number;
    }>(`/admin/standards/review-due?app_id=${encodeURIComponent(appId)}&within_days=${withinDays}`),
  listStandardActivity: (standardId: string, limit = 50) =>
    adminRequest<{ items: AuditLogItem[]; total: number }>(
      `/admin/standards/${standardId}/activity?limit=${limit}`,
    ),
  deleteStandard: (id: string) => adminRequest(`/admin/standards/${id}`, { method: "DELETE" }),
  seedDemoStandards: (appId: string, repair = true) =>
    adminRequest<{
      app_id: string;
      created: number;
      skipped?: number;
      activated?: number;
      repaired?: number;
      total?: number;
      standard_keys: string[];
      message?: string | null;
    }>(`/admin/standards/seed-demo?app_id=${encodeURIComponent(appId)}&repair=${repair ? "true" : "false"}`, {
      method: "POST",
    }),
  getAssistantCapabilities: (appId?: string) =>
    adminRequest<AssistantCapabilities>(
      appId
        ? `/admin/assistant/capabilities?app_id=${encodeURIComponent(appId)}`
        : "/admin/assistant/capabilities",
    ),
  assistantChat: (body: { app_id: string; message: string; session_id?: string }) =>
    adminRequest<AssistantChatResponse>("/admin/assistant/chat", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getModelCatalog: () => adminRequest<{ slots: ModelSlotCatalogItem[] }>("/admin/model-config/catalog"),
  getPlatformModelDefaults: () =>
    adminRequest<{ defaults: Record<string, ModelSlotResolved>; note: string }>(
      "/admin/model-config/platform-defaults",
    ),
  getAppModelConfig: (appId: string) =>
    adminRequest<AppModelConfigResponse>(`/admin/model-config?app_id=${encodeURIComponent(appId)}`),
  updateAppModelConfig: (appId: string, body: Partial<Record<string, AppModelSlotConfig>>) =>
    adminRequest<AppModelConfigResponse>(`/admin/model-config?app_id=${encodeURIComponent(appId)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
};

export type ModelSlotCatalogItem = {
  key: string;
  label: string;
  description: string;
  pipeline: string;
};

export type AppModelSlotConfig = {
  enabled: boolean;
  use_platform_default: boolean;
  base_url?: string;
  model?: string;
  timeout_seconds?: number | null;
};

export type ModelSlotResolved = {
  enabled: boolean;
  base_url: string;
  model: string;
  timeout_seconds: number;
  source: string;
  api_key_configured: boolean;
  slot: string;
  configured: boolean;
  retention_days?: number;
};

export type AppModelConfigResponse = {
  app_id: string;
  platform_defaults: Record<string, ModelSlotResolved>;
  app_overrides: Record<string, AppModelSlotConfig>;
  resolved: Record<string, ModelSlotResolved>;
};

export type AssistantTool = { key: string; label: string };

export type AssistantCapabilities = {
  enabled: boolean;
  has_assistant_permission: boolean;
  tools: AssistantTool[];
  read_permissions: string[];
  llm_configured: boolean;
  assistant_slot_mode?: string;
  retention_days: number;
  disclaimer: string;
};

export type AssistantChatResponse = {
  session_id: string;
  reply: string;
  suggested_steps: string[];
  sources: Array<{ tool: string; label: string }>;
  tools_used: string[];
  mode: "offline" | "llm";
  disclaimer: string;
  available_tools: AssistantTool[];
};
