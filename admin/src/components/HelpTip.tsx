import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type CSSProperties,
  type ElementType,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

type BubbleLayout = {
  top: number;
  left: number;
  maxWidth: number;
  arrowLeft: number;
};

type HelpTipProps = {
  text: string;
  ariaLabel?: string;
};

function measureBubbleLayout(trigger: HTMLElement): BubbleLayout {
  const rect = trigger.getBoundingClientRect();
  const maxWidth = Math.min(320, window.innerWidth * 0.7);
  const pad = 12;
  const idealLeft = rect.left + rect.width / 2 - maxWidth / 2;
  const left = Math.max(pad, Math.min(window.innerWidth - pad - maxWidth, idealLeft));
  const arrowLeft = Math.max(14, Math.min(maxWidth - 14, rect.left + rect.width / 2 - left));
  return {
    top: rect.bottom + 8,
    left,
    maxWidth,
    arrowLeft,
  };
}

/** 统一规格问号：16px 圆、与标题间距 6px，由父级 flex 对齐 */
export function HelpTip({ text, ariaLabel = "查看说明" }: HelpTipProps) {
  const tipId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const [layout, setLayout] = useState<BubbleLayout | null>(null);

  const refreshLayout = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;
    setLayout(measureBubbleLayout(trigger));
  }, []);

  const show = useCallback(() => {
    refreshLayout();
    setOpen(true);
  }, [refreshLayout]);

  const hide = useCallback(() => {
    setOpen(false);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onScrollOrResize = () => refreshLayout();
    window.addEventListener("scroll", onScrollOrResize, true);
    window.addEventListener("resize", onScrollOrResize);
    return () => {
      window.removeEventListener("scroll", onScrollOrResize, true);
      window.removeEventListener("resize", onScrollOrResize);
    };
  }, [open, refreshLayout]);

  const bubbleStyle: CSSProperties | undefined = layout
    ? {
        top: layout.top,
        left: layout.left,
        maxWidth: layout.maxWidth,
        ["--help-tip-arrow-left" as string]: `${layout.arrowLeft}px`,
      }
    : undefined;

  return (
    <>
      <span className={`help-tip${open ? " is-open" : ""}`} data-help-tip>
        <button
          ref={triggerRef}
          type="button"
          className="help-tip-trigger"
          aria-label={ariaLabel}
          aria-describedby={open ? tipId : undefined}
          onMouseEnter={show}
          onMouseLeave={hide}
          onFocus={show}
          onBlur={hide}
        >
          <span className="help-tip-glyph" aria-hidden>
            ?
          </span>
        </button>
      </span>
      {open && layout
        ? createPortal(
            <span
              id={tipId}
              className="help-tip-bubble help-tip-bubble--portal is-visible"
              role="tooltip"
              style={bubbleStyle}
            >
              {text}
            </span>,
            document.body,
          )
        : null}
    </>
  );
}

type SectionTitleProps = {
  title: string;
  tip?: string;
  as?: "h1" | "h2" | "h3" | "h4";
  className?: string;
};

/** 标题与 ? 同一 flex 容器，避免间距不一致 */
export function SectionTitle({ title, tip, as = "h2", className = "" }: SectionTitleProps) {
  const Tag = as as ElementType;
  const cls = [tip ? `title-with-tip title-with-tip--${as}` : "", className].filter(Boolean).join(" ");
  if (!tip) {
    return <Tag className={cls || undefined}>{title}</Tag>;
  }
  return (
    <Tag className={cls}>
      <span className="title-with-tip-text">{title}</span>
      <HelpTip text={tip} ariaLabel={`${title}说明`} />
    </Tag>
  );
}

export function LabelWithTip({
  children,
  tip,
  className = "",
}: {
  children: ReactNode;
  tip?: string;
  className?: string;
}) {
  if (!tip) {
    return <span className={className}>{children}</span>;
  }
  return (
    <span className={`title-with-tip title-with-tip--inline ${className}`.trim()}>
      <span className="title-with-tip-text">{children}</span>
      <HelpTip text={tip} ariaLabel="查看说明" />
    </span>
  );
}
