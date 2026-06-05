import type { StandardVersion } from "../../api/client";
import { labelFor, VERSION_STATUS_LABELS } from "../../lib/standard-labels";

type DiffField = {
  key: keyof Pick<
    StandardVersion,
    "change_summary" | "rule_content" | "requirement_summary" | "expected_effect" | "actual_effect_notes"
  >;
  label: string;
  multiline?: boolean;
};

const DIFF_FIELDS: DiffField[] = [
  { key: "change_summary", label: "变更说明", multiline: true },
  { key: "rule_content", label: "规则正文", multiline: true },
  { key: "requirement_summary", label: "管理需求", multiline: true },
  { key: "expected_effect", label: "预期效果", multiline: true },
  { key: "actual_effect_notes", label: "实际效果复盘", multiline: true },
];

function norm(value?: string | null) {
  return (value ?? "").trim();
}

function formatDate(value?: string) {
  if (!value) return "—";
  return value.slice(0, 10);
}

export function VersionChain({ versions }: { versions: StandardVersion[] }) {
  const sorted = [...versions].sort((a, b) => a.version_no - b.version_no);
  if (sorted.length === 0) return null;
  return (
    <div className="standards-version-chain">
      <div className="standards-version-chain-title">版本链</div>
      <ol className="standards-version-chain-list">
        {sorted.map((v) => (
          <li key={v.version_no} className={`standards-version-chain-item status-${v.status}`}>
            <span className="standards-version-chain-label">{v.version_label}</span>
            <span className="badge small">{labelFor(VERSION_STATUS_LABELS, v.status)}</span>
            <span className="muted small">
              {v.effective_from ? formatDate(v.effective_from) : "—"}
              {v.effective_to ? ` → ${formatDate(v.effective_to)}` : v.status === "active" ? " → 至今" : ""}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

type VersionDiffProps = {
  versions: StandardVersion[];
  currentNo: number;
  compareNo: number | null;
  onCompareNoChange: (no: number | null) => void;
};

export function VersionDiffPanel({ versions, currentNo, compareNo, onCompareNoChange }: VersionDiffProps) {
  const current = versions.find((v) => v.version_no === currentNo);
  const baseline = compareNo != null ? versions.find((v) => v.version_no === compareNo) : undefined;
  const otherVersions = versions.filter((v) => v.version_no !== currentNo);

  if (!current || otherVersions.length === 0) {
    return <p className="muted small">仅有一个版本，暂无可对比项。</p>;
  }

  const compareTarget = baseline ?? otherVersions[otherVersions.length - 1];
  const changed = DIFF_FIELDS.filter((f) => norm(current[f.key]) !== norm(compareTarget[f.key]));
  const metaChanged =
    (current.meetings?.length ?? 0) !== (compareTarget.meetings?.length ?? 0) ||
    (current.requirements?.length ?? 0) !== (compareTarget.requirements?.length ?? 0);

  return (
    <div className="standards-version-diff">
      <div className="standards-version-diff-head">
        <span className="standards-version-diff-title">版本对比</span>
        <label className="standards-version-diff-select">
          <span className="muted small">对比基准</span>
          <select
            value={compareNo ?? compareTarget.version_no}
            onChange={(e) => onCompareNoChange(Number(e.target.value))}
          >
            {otherVersions.map((v) => (
              <option key={v.version_no} value={v.version_no}>
                {v.version_label}（{labelFor(VERSION_STATUS_LABELS, v.status)}）
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className="muted small">
        当前 <strong>{current.version_label}</strong> vs 基准 <strong>{compareTarget.version_label}</strong>
        {changed.length === 0 && !metaChanged ? " — 正文无差异" : ` — ${changed.length + (metaChanged ? 1 : 0)} 处变更`}
      </p>
      {changed.length === 0 && !metaChanged ? (
        <p className="muted small">规则正文、需求与效果字段与基准版本一致。</p>
      ) : (
        <div className="standards-version-diff-grid">
          {changed.map((f) => (
            <div key={f.key} className="standards-version-diff-row">
              <div className="standards-version-diff-field">{f.label}</div>
              <div className="standards-version-diff-cols">
                <div className="standards-version-diff-col removed">
                  <span className="standards-version-diff-tag">基准</span>
                  <div className={`standards-diff-text${f.multiline ? " multiline" : ""}`}>
                    {norm(compareTarget[f.key]) || "（空）"}
                  </div>
                </div>
                <div className="standards-version-diff-col added">
                  <span className="standards-version-diff-tag">当前</span>
                  <div className={`standards-diff-text${f.multiline ? " multiline" : ""}`}>
                    {norm(current[f.key]) || "（空）"}
                  </div>
                </div>
              </div>
            </div>
          ))}
          {metaChanged ? (
            <div className="standards-version-diff-row">
              <div className="standards-version-diff-field">附属数据</div>
              <div className="standards-version-diff-cols">
                <div className="standards-version-diff-col removed">
                  <span className="standards-version-diff-tag">基准</span>
                  <div className="standards-diff-text">
                    会议 {compareTarget.meetings?.length ?? 0} · 效果项 {compareTarget.requirements?.length ?? 0}
                  </div>
                </div>
                <div className="standards-version-diff-col added">
                  <span className="standards-version-diff-tag">当前</span>
                  <div className="standards-diff-text">
                    会议 {current.meetings?.length ?? 0} · 效果项 {current.requirements?.length ?? 0}
                  </div>
                </div>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
