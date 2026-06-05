import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { labelFor, STANDARD_FIELD_HINTS } from "../../lib/standard-labels";
import { moduleHref } from "../../lib/module-links";

type FieldLabelProps = {
  children: ReactNode;
  hintKey?: keyof typeof STANDARD_FIELD_HINTS;
  hint?: string;
  required?: boolean;
};

export function FieldLabel({ children, hintKey, hint, required }: FieldLabelProps) {
  const note = hint ?? (hintKey ? STANDARD_FIELD_HINTS[hintKey] : undefined);
  return (
    <span className="standards-field-label">
      {children}
      {required ? <span className="required"> *</span> : null}
      {note ? <span className="standards-field-hint">{note}</span> : null}
    </span>
  );
}

type EnumBadgeProps = {
  map: Record<string, string>;
  value: string;
  className?: string;
  showKey?: boolean;
};

export function EnumBadge({ map, value, className = "badge", showKey = false }: EnumBadgeProps) {
  const cn = labelFor(map, value, value);
  const mapped = Boolean(map[value]);
  return (
    <span className={className} title={mapped ? `系统值：${value}` : `未映射枚举：${value}`}>
      {cn}
      {showKey && mapped ? <span className="standards-badge-key">{value}</span> : null}
    </span>
  );
}

type TechKeyProps = {
  label: string;
  value?: string;
  hintKey?: keyof typeof STANDARD_FIELD_HINTS;
};

export function TechKey({ label, value, hintKey }: TechKeyProps) {
  if (!value?.trim()) {
    return (
      <span className="standards-tech-key muted">
        <span className="standards-tech-key-label">{label}</span>
        <span className="standards-tech-key-value">—</span>
      </span>
    );
  }
  return (
    <span className="standards-tech-key" title={hintKey ? STANDARD_FIELD_HINTS[hintKey] : undefined}>
      <span className="standards-tech-key-label">{label}</span>
      <code className="standards-tech-key-value">{value}</code>
    </span>
  );
}

type ChipPickerProps = {
  options: Array<{ value: string; label: string }>;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
};

export function ChipPicker({ options, value, onChange, disabled }: ChipPickerProps) {
  return (
    <div className="standards-chips standards-chip-picker">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          className={`standards-chip${value === o.value ? " active" : ""}`}
          title={`系统值：${o.value}`}
          disabled={disabled}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

type ModuleMultiPickerProps = {
  options: Array<{ value: string; label: string }>;
  values: string[];
  onChange: (values: string[]) => void;
  disabled?: boolean;
};

export function ModuleMultiPicker({ options, values, onChange, disabled }: ModuleMultiPickerProps) {
  function toggle(v: string) {
    if (disabled) return;
    if (values.includes(v)) onChange(values.filter((x) => x !== v));
    else onChange([...values, v]);
  }

  return (
    <div className="standards-chips standards-chip-picker">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          className={`standards-chip${values.includes(o.value) ? " active" : ""}`}
          title={`${o.label} · ${o.value}`}
          disabled={disabled}
          onClick={() => toggle(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

type ModuleChipsProps = {
  map: Record<string, string>;
  values?: string[];
  linkable?: boolean;
  bundle?: string;
};

export function ModuleChips({ map, values, linkable, bundle }: ModuleChipsProps) {
  if (!values?.length) return <span className="muted">—</span>;
  return (
    <span className="standards-module-chips">
      {values.map((v) => {
        const href = linkable ? moduleHref(v, { bundle }) : null;
        const label = labelFor(map, v, v);
        if (href) {
          return (
            <Link key={v} to={href} className="standards-module-chip is-link" title={`系统值：${v}`}>
              {label}
            </Link>
          );
        }
        return (
          <span key={v} className="standards-module-chip" title={`系统值：${v}`}>
            {label}
          </span>
        );
      })}
    </span>
  );
}
