import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAppContext } from "../context";
import type { PermissionFlags } from "../api/client";

export function RequirePermission({
  flag,
  children,
  fallback = "/",
}: {
  flag: keyof PermissionFlags;
  children: ReactNode;
  fallback?: string;
}) {
  const { operatorProfile, metaLoading } = useAppContext();

  if (metaLoading) return <p className="muted">加载中…</p>;
  if (!operatorProfile?.permission_flags[flag]) {
    return <Navigate to={fallback} replace />;
  }
  return <>{children}</>;
}
