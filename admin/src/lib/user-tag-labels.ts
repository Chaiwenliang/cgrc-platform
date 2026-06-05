/** 用户标签 code → 审核员可读文案 */

const TAG_LABELS: Record<string, string> = {
  high_risk: "高风险",
  new_account: "新账号",
  watchlist: "观察名单",
  vip_user: "VIP 用户",
  spammer: "垃圾账号",
  bot_suspect: "疑似机器号",
};

export function userTagLabel(code: string): string {
  return TAG_LABELS[code] ?? code;
}
