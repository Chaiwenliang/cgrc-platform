/** 管理台「加载演示数据」按钮：仅非生产环境展示；后端 seed API 仍保留供脚本与测试使用。 */

const DEMO_ENVIRONMENTS = new Set(["local", "development", "dev", "test"]);
const PRODUCTION_ENVIRONMENTS = new Set(["production", "prod", "staging"]);

export function isDemoSeedEnvironment(environment: string | null | undefined): boolean {
  if (!environment) {
    return import.meta.env.DEV;
  }
  const key = environment.trim().toLowerCase();
  if (PRODUCTION_ENVIRONMENTS.has(key)) return false;
  if (DEMO_ENVIRONMENTS.has(key)) return true;
  return false;
}

export const DEMO_SEED_LABEL = "加载演示数据";
