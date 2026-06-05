import type { ReactNode } from "react";

type Props = {
  onSeed: () => void;
  seeding?: boolean;
  children?: ReactNode;
};

/** 列表为空时的次要演示数据入口（非工具栏主按钮）。 */
export function DemoSeedEmptyAction({ onSeed, seeding, children }: Props) {
  return (
    <>
      {" "}
      <button type="button" className="linkish" disabled={seeding} onClick={onSeed}>
        {children ?? "加载演示数据"}
      </button>
    </>
  );
}
