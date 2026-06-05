import { LabelWithTip } from "./HelpTip";
import type { PermissionCatalogItem } from "../api/client";
import {
  expandPermissions,
  PERMISSION_GROUP_LABELS,
  PERMISSION_HINTS,
  roleDefaultPermissions,
  groupCatalog,
} from "../lib/permission-labels";

type PermissionPickerProps = {
  catalog: PermissionCatalogItem[];
  role: string;
  value: string[];
  onChange: (keys: string[]) => void;
};

export function PermissionPicker({ catalog, role, value, onChange }: PermissionPickerProps) {
  const roleDefaults = new Set(expandPermissions(roleDefaultPermissions(role)));
  const grouped = groupCatalog(catalog);
  const usingRoleDefault = value.length === 0;

  function toggle(key: string, checked: boolean) {
    if (checked) {
      onChange(value.includes(key) ? value : [...value, key]);
    } else {
      onChange(value.filter((k) => k !== key));
    }
  }

  function startCustomize(key: string) {
    onChange([key]);
  }

  function applyRoleDefault() {
    onChange([]);
  }

  function selectAllInGroup(keys: string[]) {
    const next = new Set(value.length ? value : [...roleDefaults]);
    for (const k of keys) next.add(k);
    onChange([...next]);
  }

  return (
    <div className="permission-picker">
      <div className="permission-picker-toolbar">
        <p className="muted small permission-picker-mode">
          {usingRoleDefault ? (
            <>
              当前使用<strong>角色默认</strong>权限（{roleDefaults.size} 项生效）
            </>
          ) : (
            <>
              已自定义 <strong>{expandPermissions(value).size}</strong> 项权限（覆盖角色默认）
            </>
          )}
        </p>
        {!usingRoleDefault ? (
          <button type="button" className="permission-picker-reset" onClick={applyRoleDefault}>
            恢复角色默认
          </button>
        ) : null}
      </div>

      {grouped.map(({ group, items }) => (
        <section key={group} className="permission-group">
          <div className="permission-group-head">
            <h4 className="permission-group-title">{PERMISSION_GROUP_LABELS[group] ?? group}</h4>
            <button
              type="button"
              className="permission-group-select"
              onClick={() => selectAllInGroup(items.map((i) => i.key))}
            >
              全选本组
            </button>
          </div>
          <ul className="permission-list">
            {items.map((perm) => {
              const inRoleDefault = roleDefaults.has(perm.key);
              const checked = usingRoleDefault ? inRoleDefault : value.includes(perm.key);
              const hint = PERMISSION_HINTS[perm.key] ?? perm.key;
              return (
                <li key={perm.key} className={`permission-item${checked ? " is-checked" : ""}`}>
                  <label className="permission-item-label">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => {
                        if (usingRoleDefault && e.target.checked) {
                          startCustomize(perm.key);
                          return;
                        }
                        if (usingRoleDefault) return;
                        toggle(perm.key, e.target.checked);
                      }}
                    />
                    <span className="permission-item-text">
                      <LabelWithTip tip={hint}>{perm.label}</LabelWithTip>
                      {inRoleDefault ? <span className="permission-role-tag">角色含</span> : null}
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        </section>
      ))}

      {usingRoleDefault ? (
        <p className="muted small permission-picker-foot">
          勾选任意权限即切换为自定义模式；也可点击「全选本组」批量覆盖。
        </p>
      ) : null}
    </div>
  );
}
