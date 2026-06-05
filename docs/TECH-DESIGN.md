# 技术设计文档 V1.0

## 架构

业务 App → FastAPI (ingest/query/review/appeal) → PostgreSQL + Redis → Worker

## 模块

| 模块 | 路径 | 职责 |
|------|------|------|
| visibility | `cgrc/services/visibility.py` | 初始可见性 |
| governance | `cgrc/services/governance_result.py` | 决策→可见性 |
| exposure | `cgrc/services/exposure.py` | tier/weight |
| penalty | `cgrc/services/penalty.py` | 处罚叠加 |
| routing | `cgrc/services/routing.py` | 标签→策略包 |
| policy | `cgrc/services/policy.py` | 规则引擎 |
| appeal | `cgrc/services/appeal.py` | 申诉逻辑 |

## 八周计划

W1 骨架+模型 | W2 接入API | W3 规则引擎 | W4 异步Worker | W5 人审 | W6 用户风控 | W7 申诉 | W8 webhook+看板

## 不确定项

对齐后写入 `docs/DECISIONS.md`，开发暂停直至确认。
