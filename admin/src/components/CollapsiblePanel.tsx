import { useState, type ReactNode } from "react";
import { SectionTitle } from "./HelpTip";

type Props = {
  title: string;
  tip?: string;
  as?: "h2" | "h3" | "h4";
  defaultOpen?: boolean;
  /** 折叠时在标题旁显示的摘要 */
  summary?: ReactNode;
  className?: string;
  children: ReactNode;
};

/** 非表单区块的折叠面板，用于指南、路线图、JSON 详情等次要信息。 */
export function CollapsiblePanel({
  title,
  tip,
  as = "h3",
  defaultOpen = false,
  summary,
  className,
  children,
}: Props) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <section className={`collapsible-panel${className ? ` ${className}` : ""}`}>
      <button
        type="button"
        className="collapsible-panel-toggle"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <span className="collapsible-panel-chevron" aria-hidden>
          {open ? "▾" : "▸"}
        </span>
        <SectionTitle title={title} tip={tip} as={as} className="collapsible-panel-title" />
        {!open && summary ? <span className="collapsible-panel-summary muted small">{summary}</span> : null}
      </button>
      {open ? <div className="collapsible-panel-body">{children}</div> : null}
    </section>
  );
}
