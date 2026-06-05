import type { ReactNode } from "react";
import { SectionTitle } from "./HelpTip";

export type SectionVariant = "content" | "ops" | "config" | "neutral" | "default";

type Props = {
  title: string;
  tip?: string;
  as?: "h2" | "h3" | "h4";
  variant?: SectionVariant;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
};

/** 页面内板块统一容器（与看板 dashboard-block 同系样式） */
export function SectionPanel({
  title,
  tip,
  as = "h2",
  variant = "default",
  actions,
  children,
  className,
}: Props) {
  return (
    <section className={`ui-section ui-section--${variant}${className ? ` ${className}` : ""}`}>
      <header className="ui-section-head">
        <SectionTitle title={title} tip={tip} as={as} />
        {actions ? <div className="ui-section-actions toolbar">{actions}</div> : null}
      </header>
      <div className="ui-section-body">{children}</div>
    </section>
  );
}
