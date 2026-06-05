import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setApiOperator, type ManagedApp, type OperatorProfile, type ReviewerAccount } from "./api/client";
import { isDemoSeedEnvironment } from "./lib/demo-seed";

type AppContextValue = {
  operators: ReviewerAccount[];
  operatorId: string;
  setOperatorId: (v: string) => void;
  operatorProfile: OperatorProfile | null;
  apps: ManagedApp[];
  appId: string;
  setAppId: (v: string) => void;
  reviewerId: string;
  reloadMeta: () => Promise<void>;
  metaLoading: boolean;
  metaError: string | null;
  environment: string | null;
  demoSeedEnabled: boolean;
  schemaWarning: string | null;
};

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [operators, setOperators] = useState<ReviewerAccount[]>([]);
  const [operatorId, setOperatorIdState] = useState("");
  const [operatorProfile, setOperatorProfile] = useState<OperatorProfile | null>(null);
  const [apps, setApps] = useState<ManagedApp[]>([]);
  const [appId, setAppId] = useState("");
  const [metaLoading, setMetaLoading] = useState(true);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [environment, setEnvironment] = useState<string | null>(null);
  const [schemaWarning, setSchemaWarning] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch("/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((h: { environment?: string; storage_backend?: string; schema_ok?: boolean; schema_missing?: string[] } | null) => {
        if (cancelled || !h) return;
        if (h.environment) setEnvironment(String(h.environment));
        if (h.storage_backend === "database" && h.schema_ok === false) {
          const cols = (h.schema_missing ?? []).join(", ");
          setSchemaWarning(
            `数据库 schema 未就绪${cols ? `（缺少 ${cols}）` : ""}。请在项目根目录执行：./scripts/cursor-test-env.sh restart`,
          );
        } else {
          setSchemaWarning(null);
        }
      })
      .catch(() => {
        if (!cancelled) setSchemaWarning(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const demoSeedEnabled = useMemo(() => isDemoSeedEnvironment(environment), [environment]);

  const setOperatorId = useCallback((id: string) => {
    setOperatorIdState(id);
    setApiOperator(id);
  }, []);

  const reloadMeta = useCallback(async () => {
    setMetaLoading(true);
    setMetaError(null);
    try {
      const opResp = await api.listReviewers();
      const activeOps = opResp.items.filter((o) => o.status === "active");
      setOperators(activeOps);

      const nextOpId = await new Promise<string>((resolve) => {
        setOperatorIdState((prev) => {
          const next = prev && activeOps.some((o) => o.reviewer_id === prev) ? prev : activeOps[0]?.reviewer_id ?? "";
          setApiOperator(next);
          resolve(next);
          return next;
        });
      });

      if (nextOpId) {
        const profile = await api.me();
        setOperatorProfile(profile);
        const appResp = await api.listApps();
        const activeApps = appResp.items.filter((a) => a.status === "active");
        setApps(activeApps);
        setAppId((prev) => (prev && activeApps.some((a) => a.app_key === prev) ? prev : activeApps[0]?.app_key ?? ""));
      } else {
        setOperatorProfile(null);
        setApps([]);
        setAppId("");
      }
    } catch (e) {
      setMetaError(e instanceof Error ? e.message : String(e));
    } finally {
      setMetaLoading(false);
    }
  }, []);

  useEffect(() => {
    void reloadMeta();
  }, [reloadMeta]);

  const reviewerId = operatorId;

  const value = useMemo(
    () => ({
      operators,
      operatorId,
      setOperatorId,
      operatorProfile,
      apps,
      appId,
      setAppId,
      reviewerId,
      reloadMeta,
      metaLoading,
      metaError,
      environment,
      demoSeedEnabled,
      schemaWarning,
    }),
    [
      operators,
      operatorId,
      setOperatorId,
      operatorProfile,
      apps,
      appId,
      reviewerId,
      reloadMeta,
      metaLoading,
      metaError,
      environment,
      demoSeedEnabled,
      schemaWarning,
    ],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppContext() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("AppProvider required");
  return ctx;
}
