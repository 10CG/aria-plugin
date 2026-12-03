# Phase 2 报出过度防御场景示例

> **场景**: Phase 1 通过，Phase 2 报出一处多余的防御分支，另有一条判不了用法的提问
> **Phase 1**: 规范合规性检查 - PASS
> **Phase 2**: 代码质量检查 - PASS_WITH_WARNINGS
> **结果**: 建议修复后继续

---

## 场景描述

用户完成任务 TASK-007（订单 CSV 导出），规范符合。Phase 2 报出一处受支持的用法到不了的防御分支，归 Important 档；另有一处防御判不了用法，只提问、不分级。

---

## 输入参数

```yaml
WHAT_WAS_IMPLEMENTED: 实现订单 CSV 导出，包括字段转义与导出端点
PLAN_OR_REQUIREMENTS: detailed-tasks.yaml TASK-007
BASE_SHA: c41d9e2
HEAD_SHA: e83b6f0
```

---

## 审查结果

### Phase 1: 规范合规性检查

**判定**: ✅ PASS

#### 检查结果

- [x] **文件路径与计划一致**
  - 计划: `src/export/csv-format.ts`, `src/export/order-exporter.ts`, `src/export/order-exporter.test.ts`, `src/api/orders.ts`
  - 实际: 与计划一致 ✅

- [x] **所有计划功能已实现**
  - 订单导出为 CSV 文本 ✅
  - 字段转义 (逗号、引号、换行) ✅
  - `GET /api/orders/export` 端点 ✅

- [x] **无范围变更**
  - 无计划外功能 ✅

- [x] **OpenSpec 字段已更新**
  - `openspec/changes/task-007/proposal.md` 状态已更新 ✅

---

### Phase 2: 代码质量检查

#### 优点 / Strengths

- **查询参数在路由层校验**: `status` 不是已知的订单状态时返回 400，`exportOrders` 只接收过滤后的订单 (`src/api/orders.ts:31-34`)
- **环境故障不吞掉**: 写响应流失败时向上抛出，由全局错误中间件统一处理 (`src/api/orders.ts:70-72`)
- **测试对准受支持的用法**: 14 个单元测试经公开的 `exportOrders` 覆盖默认导出，以及含逗号、引号、换行的字段 (`src/export/order-exporter.test.ts:1-96`)

#### 问题 / Issues

##### Important (应该修复) / Important

1. **不可达的防御**
   核对: 文档示例不适用; 公开接口即调用点, 共 2 处 (`csv-format.ts:47`, `csv-format.ts:63`), 都传 4 个元素的数组字面量; 真实数据不适用
   - 文件: `src/export/csv-format.ts:22-30`
   - 问题: `formatRow` 未导出，却为「单元格数量不等于 4」加了补齐与截断的分支；同模块的两处调用点传的都是 4 个元素的数组字面量，到不了这个分支
   - 影响: 多出一段走不到的逻辑，读者会以为行的列数可以变化、其他列数也受支持

##### Minor (建议修复) / Minor

1. **MIME 类型常量重复定义**
   - 文件: `src/export/order-exporter.ts:8`, `src/api/orders.ts:12`
   - 问题: `text/csv; charset=utf-8` 在两个文件各写一次
   - 影响: 调整时容易只改一处

#### 提问 (不计入判定)

- `src/export/order-exporter.ts:22-26` 对配置项 `export.maxRows` 传成数字字符串的解析分支不分级 (配置与开关按文档约定和类型签名中较宽的口径判: 类型签名是 `number`，约定它怎么下发的部署文档不在材料里，核对不了，判不了数字字符串是否受支持): `export.maxRows` 会以数字字符串下发吗？

#### 建议 / Recommendations

- 删掉 `formatRow` 里补齐与截断的分支 (`src/export/csv-format.ts:22-30`)，除非确实还有调用点要传其它列数
- 查部署文档确认 `export.maxRows` 会怎么下发，再决定解析分支的去留
- 把 MIME 类型常量移到 `csv-format.ts` 统一导出

#### 评估 / Assessment

**是否可以继续?**: ⚠️ 需要修复

**理由**: 实现与计划一致，核心导出逻辑可靠。Important 档只有一处走不到的防御分支，删掉后重新审查即可；提问小节的一条不计入判定。

---

## 行动建议

1. **修复 Important 问题**: 删掉 `formatRow` 里补齐与截断的分支 (`src/export/csv-format.ts:22-30`)，只保留逐格转义后拼接
2. **回应提问**: 查部署文档确认 `export.maxRows` 会不会以数字字符串下发，再处理解析分支
3. **重新审查**: 修复后用新的 HEAD_SHA 重新调用审查

---

## 关键要点

1. **多余的防御也要报**: 为受支持的用法到不了的情况加的处理属于「不可达的防御」，与「缺失必要的处理」一样应被报告；评审侧归 Important 档，与测试缺口同档；不可达的防御与重复校验的琐碎实例 (单条语句、无行为影响的) 归 Minor
2. **报之前先核对**: 适用的来源都核对过才能判不可达；内部代码派生的值以它的全部调用点为准，调用点就是内部值的「公开接口」；「不适用」与「未核对」分开记；核对范围写在 issue 正文第一行，以「核对: 」开头
3. **判不了就只提问**: 来源材料取不到或核对不了属于「无法判定」，不分级、不计入判定，只提一条澄清提问，让人能区分「核对过、不报」与「判不了、不报」
4. **两类恒为可达，不适用限定**: 信任边界 (来自系统外部的输入) 的校验与环境故障的处理不适用可达性限定，也不进三分，始终要求处理
5. **优点段同样受约束**: 评审报告不得把多余的防御或抽象列为优点
6. **判定不受提问影响**: 有 Important 问题判 PASS_WITH_WARNINGS，建议修复后继续；提问小节不计入判定，不影响 PASS / PASS_WITH_WARNINGS / FAIL

---

**示例版本**: 1.0.0
**创建日期**: 2026-12-03
**维护**: Aria 项目组
