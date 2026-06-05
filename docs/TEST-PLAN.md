# 测试计划 V1.0

## 原则

每个功能模块必须有自动化测试；不确定行为用 `@pytest.mark.pending_decision` 占位。

## 核心用例

| ID | 场景 |
|----|------|
| TC-C-001 | post submit → under_review |
| TC-C-002 | comment submit → hidden/author visible |
| TC-C-003 | 幂等 submit |
| TC-C-004 | POST_BAN 拦截 submit |
| TC-U-001 | 新用户 default bundle |
| TC-U-002 | 标签用户 special bundle |
| TC-A-001 | 申诉期间处罚维持 |
| TC-P-001 | 规则 keyword 命中 |

## 运行

```bash
pytest tests/ -v --cov=cgrc
```
