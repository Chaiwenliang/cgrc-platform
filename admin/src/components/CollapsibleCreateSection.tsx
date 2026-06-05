import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { SectionTitle } from "./HelpTip";

type Props = {
  title: string;
  tip?: string;
  wide?: boolean;
  submitLabel?: string;
  onSubmit: (e: FormEvent<HTMLFormElement>) => void;
  children: ReactNode;
  /** Controlled expand state (e.g. open when editing a row). */
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  /** Custom footer; when set, default submit button is hidden unless showSubmit is true. */
  footer?: ReactNode;
  showSubmit?: boolean;
};

/** List-first pages: create form hidden until user expands via toggle below the table. */
export function CollapsibleCreateSection({
  title,
  tip,
  wide,
  submitLabel = "创建",
  onSubmit,
  children,
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  footer,
  showSubmit = true,
}: Props) {
  const [internalOpen, setInternalOpen] = useState(defaultOpen);
  const isControlled = controlledOpen !== undefined;
  const open = isControlled ? controlledOpen : internalOpen;

  useEffect(() => {
    if (!isControlled) setInternalOpen(defaultOpen);
  }, [defaultOpen, isControlled]);

  function setOpen(next: boolean) {
    if (!isControlled) setInternalOpen(next);
    onOpenChange?.(next);
  }

  return (
    <div className="collapsible-create">
      <button type="button" className="collapsible-create-toggle" onClick={() => setOpen(!open)}>
        {open ? `收起 · ${title}` : `+ ${title}`}
      </button>
      {open ? (
        <form
          className={`panel create-form${wide ? " wide" : ""}`}
          onSubmit={(e) => {
            void onSubmit(e);
          }}
        >
          {tip ? <SectionTitle title={title} as="h3" tip={tip} /> : <h3>{title}</h3>}
          {children}
          {footer}
          {showSubmit ? <button type="submit">{submitLabel}</button> : null}
        </form>
      ) : null}
    </div>
  );
}
