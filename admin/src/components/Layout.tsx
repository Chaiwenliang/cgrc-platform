import { Fragment } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { AssistantPanel } from "./AssistantPanel";
import { useAppContext } from "../context";
import type { PermissionFlags } from "../api/client";

type NavItem = { to: string; label: string; end?: boolean; flag?: keyof PermissionFlags };

type NavGroup = { label: string; items: NavItem[] };

/** 左侧导航：治理配置组顺序 = 运营推荐配置顺序（C 方案自上而下） */
const NAV_GROUPS: NavGroup[] = [
  {
    label: "总览",
    items: [{ to: "/", label: "业务看板", end: true, flag: "view_dashboard" }],
  },
  {
    label: "治理配置",
    items: [
      { to: "/apps", label: "App 接入", flag: "manage_apps" },
      { to: "/standards", label: "标准管理", flag: "view_standards" },
      { to: "/wordlists", label: "词库管理", flag: "manage_strategies" },
      { to: "/strategies", label: "策略管理", flag: "manage_strategies" },
      { to: "/queues", label: "队列配置", flag: "manage_queues" },
      { to: "/models", label: "模型配置", flag: "manage_apps" },
    ],
  },
  {
    label: "日常运营",
    items: [
      { to: "/reviews", label: "人审队列", flag: "manage_reviews" },
      { to: "/appeals", label: "申诉队列", flag: "manage_appeals" },
      { to: "/content", label: "内容明细", flag: "view_content" },
    ],
  },
  {
    label: "系统",
    items: [
      { to: "/audit-logs", label: "操作日志", flag: "view_audit_logs" },
      { to: "/users", label: "用户管理", flag: "manage_users" },
    ],
  },
];

const ROLE_LABELS: Record<string, string> = {
  platform_admin: "平台管理员",
  app_admin: "业务管理员",
  supervisor: "主管",
  reviewer: "审核员",
  admin: "管理员",
};

export function Layout() {
  const {
    operators,
    operatorId,
    setOperatorId,
    operatorProfile,
    apps,
    appId,
    setAppId,
    metaLoading,
    metaError,
    reloadMeta,
    demoSeedEnabled,
    environment,
    schemaWarning,
  } = useAppContext();

  const flags = operatorProfile?.permission_flags;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">CGRC</span>
          <span className="brand-sub">内容治理中台</span>
        </div>
        <nav className="nav" aria-label="主导航">
          {NAV_GROUPS.map((group, groupIndex) => {
            const items = flags ? group.items.filter((item) => !item.flag || flags[item.flag]) : [];
            if (!items.length) return null;
            return (
              <Fragment key={group.label}>
                {groupIndex > 0 ? <hr className="nav-sep" /> : null}
                <div
                  className="nav-group-label"
                  title={
                    group.label === "治理配置"
                      ? "建议按此顺序配置：App 接入 → 标准 → 词库 → 策略 → 队列 → 模型"
                      : undefined
                  }
                >
                  {group.label}
                </div>
                {items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
                  >
                    {item.label}
                  </NavLink>
                ))}
              </Fragment>
            );
          })}
        </nav>
      </aside>
      <div className="main">
        <header className="topbar">
          <label className="field-inline">
            当前账号
            <select
              value={operatorId}
              onChange={(e) => {
                setOperatorId(e.target.value);
                void reloadMeta();
              }}
              disabled={metaLoading || operators.length === 0}
            >
              {operators.length === 0 ? <option value="">暂无账号</option> : null}
              {operators.map((o) => (
                <option key={o.id} value={o.reviewer_id}>
                  {o.display_name} ({ROLE_LABELS[o.role] ?? o.role})
                </option>
              ))}
            </select>
          </label>
          <label className="field-inline">
            接入 App
            <select value={appId} onChange={(e) => setAppId(e.target.value)} disabled={metaLoading || apps.length === 0}>
              {apps.length === 0 ? <option value="">暂无 App</option> : null}
              {apps.map((app) => (
                <option key={app.id} value={app.app_key}>
                  {app.display_name} ({app.app_key})
                </option>
              ))}
            </select>
          </label>
          {operators.length === 0 ? (
            <span className="topbar-hint muted">首次部署：调用 API 批量录入平台管理员账号</span>
          ) : null}
          {demoSeedEnabled && environment ? (
            <span className="topbar-env-badge muted small" title="非生产环境：可加载演示数据">
              {environment}
            </span>
          ) : null}
        </header>
        {metaError ? <div className="alert error topbar-alert">{metaError}</div> : null}
        {schemaWarning ? <div className="alert error topbar-alert">{schemaWarning}</div> : null}
        <main className="content">
          <Outlet />
        </main>
        <AssistantPanel />
      </div>
    </div>
  );
}
