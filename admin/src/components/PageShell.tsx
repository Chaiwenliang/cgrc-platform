import type { ReactNode } from "react";
import { SectionTitle } from "./HelpTip";

type Props = {
  title: string;
  tip?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
};

/** 各业务页统一顶栏：标题 + ? 说明 + 右侧操作区（单行优先，窄屏才折行） */
export function PageShell({ title, tip, actions, children, className }: Props) {
  return (
    <div className={`page page-shell${className ? ` ${className}` : ""}`}>
      <header className="page-hero">
        <div className="page-hero-text">
          <SectionTitle title={title} as="h1" tip={tip} />
        </div>
        {actions ? <div className="page-hero-actions toolbar">{actions}</div> : null}
      </header>
      {children}
    </div>
  );
}
