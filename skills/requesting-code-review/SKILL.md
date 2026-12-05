---
name: requesting-code-review
description: |
  Use this skill when completing tasks, implementing major features, or before merging to verify work meets requirements. Dispatches aria:code-reviewer agent to review implementation against plan or requirements before proceeding.

  Two-phase review: Phase 1 (Specification Compliance) → Phase 2 (Code Quality).
  Core principle: Review early, review often.

  使用场景：任务完成后审查、主要功能完成后、合并到主分支前、遇到困难时获取新视角。

  参考: obra/superpowers requesting-code-review implementation.
disable-model-invocation: false
user-invocable: true
---

# Requesting Code Review / 请求代码审查

> **版本**: 1.0.0 | **层级**: Layer 1 (Execution Skill) | **分类**: Development Skills
> **更新**: 2026-02-06 - 基于 Superpowers 两阶段审查实现
> **参考**: [obra/superpowers requesting-code-review](https://github.com/obra/superpowers/blob/main/skills/requesting-code-review/SKILL.md)

---

## 快速开始 / Quick Start

### 我应该使用这个 skill 吗？ / Should I use this skill?

**使用场景 / When to Use**:
- ✅ After completing each task in subagent-driven development / 在 subagent-driven development 中每个任务完成后
- ✅ After completing major features / 完成主要功能后
- ✅ Before merging to main branch / 合并到主分支前
- ✅ When stuck (fresh perspective) / 遇到困难时（新视角）

**不使用场景 / When NOT to Use**:
- ❌ Simple documentation changes / 简单文档修改
- ❌ Trivial fixes / 琐碎修复
- ❌ Configuration updates / 配置文件更新

---

## 核心原则 / Core Principles

```
Review Early, Review Often / 早审查，常审查

┌─────────────────────────────────────────────────────────────┐
│                     审查时机                                    │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  最佳: 每个任务后审查 → 问题在复合前捕获                       │
│  良好: 每批任务后审查 → 批量问题一起处理                       │
│  勉强: 仅合并前审查 → 问题可能已经累积                          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 何时请求审查 / When to Request Review

### 强制场景 / Mandatory

- **每个任务完成后** / After each task in subagent-driven development
- **主要功能完成后** / After completing major feature
- **合并到主分支前** / Before merge to main branch

### 可选但有价值 / Optional but Valuable

- **遇到困难时** / When stuck (fresh perspective)
- **重构前** / Before refactoring (baseline check)
- **修复复杂 bug 后** / After fixing complex bug

---

## 如何请求 / How to Request

### 步骤 1: 获取 git SHA / Step 1: Get git SHA

```bash
# 获取起始 SHA (上一个提交或主分支)
BASE_SHA=$(git rev-parse HEAD~1)  # 或 origin/main
HEAD_SHA=$(git rev-parse HEAD)

# Windows PowerShell
$BASE_SHA = git rev-parse HEAD~1
$HEAD_SHA = git rev-parse HEAD
```

### 步骤 2: 准备参数 / Step 2: Prepare Parameters

| 参数 | 说明 | 示例 |
|------|------|------|
| `WHAT_WAS_IMPLEMENTED` | 刚刚实现的内容 | "添加了密码重置功能" |
| `PLAN_OR_REQUIREMENTS` | 计划或需求文档 | `tasks.md TASK-001` |
| `BASE_SHA` | 起始提交 SHA | `a7981ec` |
| `HEAD_SHA` | 结束提交 SHA | `3df7661` |

### 步骤 3: 调用代码审查 / Step 3: Dispatch Code Review

使用 Task 工具调用 `aria:code-reviewer` Agent，填充 `code-reviewer.md` 模板。

---

## 处理反馈 / Handling Feedback

| 问题类型 | 操作 / Action |
|----------|---------------|
| **Critical** | 立即修复 / Fix immediately |
| **Important** | 继续前修复 / Fix before proceeding |
| **Minor** | 记录稍后处理 / Note for later |
| **提问 (不计入判定)** | 回答提问后随下一轮评审，不阻塞 / Answer the questions and carry them into the next review round (non-blocking) |
| **审查者错误** | 用技术理由反驳 / Push back with reasoning |

---

## 集成工作流 / Integration Workflow

### subagent-driven-development 集成

```
┌─────────────────────────────────────────────────────────────┐
│              Subagent-Driven Development 工作流               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Fresh Subagent 执行任务                                       │
│       │                                                     │
│       ▼                                                     │
│  任务完成 → 请求代码审查 / requesting-code-review           │
│       │                                                     │
│       ▼                                                     │
│  aria:code-reviewer Agent 两阶段审查                          │
│       │                                                     │
│       ├─ Phase 1: 规范检查 (PASS → 继续, FAIL → 返回)           │
│       │                                                     │
│       ├─ Phase 2: 质量检查 (Critical/Important/Minor)            │
│       │                                                     │
│       ▼                                                     │
│  审查报告                                                  │
│       │                                                     │
│       ├─ 有 Critical/Important 问题 → 修复后重新审查            │
│       ├─ 有提问 (不计入判定) → 回答后随下一轮评审, 不阻塞   │
│       └─ 无问题或仅 Minor 问题 → 继续下一任务                   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 执行计划集成

```
每批 (3 个任务) 后审查:
  1. 完成任务 1-3
  2. 批量代码审查
  3. 获得反馈、应用
  4. 继续下一批
```

---

## 审查结果解读 / Interpreting Review Results

### Phase 1 结果

| 判定 | 含义 | 行动 |
|------|------|------|
| **PASS** | 规范合规，所有检查点通过 | 继续 Phase 2 |
| **FAIL** | 有关键缺失，阻塞继续 | 修复后重新提交 |

### Phase 2 结果

| 判定 | 含义 | 行动 |
|------|------|------|
| **PASS** | 无问题或仅 Minor 问题 | 可以继续 |
| **PASS_WITH_WARNINGS** | 有 Important 问题 | 建议修复后继续 |
| **FAIL** | 有 Critical 问题 | 必须修复 |
| **提问 (不计入判定)** 小节 | 评审侧的澄清提问，每条一句、不计入判定 (何时写进来见下方判据块) | 回答后随下一轮评审，不阻塞 |

### 防御平衡判据 (内联副本，与 standards 逐字相同) / Defense Balance Criteria (inline copy, verbatim identical to standards)

> SOT: standards/conventions/review-defense-balance.md
<!-- defense-balance:criteria START -->
**适用面。** 评审侧 (代码评审的评审者) 适用于任何时点的代码评审。审计侧 (Agent 作为审计席位) 适用于所有审代码的检查点: mid_implementation、post_implementation、pre_merge; 其余检查点不适用。

**规范第 1 节, 判据 1: 可达性限定。** 边界、错误路径、输入校验类的检查项, 只对「受支持的用法可达」的情况要求处理; 为不可达的情况加的处理属于判据 2 的「不可达的防御」。受支持的用法以三类来源为准: 文档示例、公开接口、真实数据。三类来源按下面的口径操作:

- 值的来源决定用哪类来源判: 外部输入与环境故障见规范第 2 节; 内部代码派生的值以它的全部调用点为准, 调用点就是内部值的「公开接口」; 配置与开关按文档约定和类型签名中较宽的口径。
- 公开接口的取值范围以类型签名与文档约定中较宽的为准。
- 真实数据是样本: 样本里没有出现, 不足以单独判不可达。
- 「不适用」与「未核对」分开记: 某类来源对一个值不适用时记「不适用」, 不算未核对。适用的来源都核对过才能判不可达; 适用的来源核对不了, 按规范第 5 节的「无法判定」处理; 没来得及核对, 按规范第 5 节的「未能核完」处理。

**规范第 2 节, 恒为可达的两类。** 下面两类不适用可达性限定, 也不进三分:

- 信任边界: 来自系统外部的输入 (用户、网络、文件、其他服务) 的校验, 包括三类来源都到不了的畸形输入。
- 环境故障: I/O 失败、网络超时、进程崩溃、并发竞争、资源耗尽这类错误路径的处理。

这一节是防止本规范被读成「可以少做安全校验」或「可以不处理磁盘写失败」。

**规范第 3 节, 判据 2: 双向报告与对称分级。** 三类问题与「缺失必要的处理」一样应被报告:

| 类别 | 含义 | `category` 取值 |
|---|---|---|
| 不可达的防御 | 为判据 1 判定不可达的情况加的错误处理、回落、校验 | implementation |
| 单次使用的抽象 | 只为一个调用点、一个实现建立的接口、工厂、配置层、泛化参数 (两个条件同时成立, DEC-23) | architecture |
| 对已定论内容的重复校验 | 同一约束已在信任边界或上游校验过, 内层再校验一次, 且上游校验覆盖了全部调用路径 | implementation |

- 分级对称: 评审侧归 Important (与「错误处理不当、测试缺口」同档), 审计侧归 Major (与「测试覆盖不足」同档)。
- 琐碎实例归 Minor。不可达的防御与重复校验的琐碎实例指单条语句、无行为影响的; 单次使用的抽象的琐碎实例指同模块私有、无导出面、不超过 10 行的。
- 一处代码同时符合多个类别时, 按「不可达的防御、重复校验、单次使用的抽象」的顺序取第一个。
- 重复校验的两条豁免: 内层自身是信任边界, 或上游校验可以被其他调用路径绕过时, 不算重复校验。
- 单次使用的抽象的两条口径: 测试里的调用点计入调用点数; 作测试替身用的接口不算单次使用的抽象, 测试替身也不计入实现数。
- Critical 档不动 (DEC-12): 数据丢失风险、安全漏洞、功能损坏这类候选不适用本规范的可达性限定与三分, 详见规范第 5 节。
- 优点段同样受约束: 评审报告不得把多余的防御或抽象列为优点。

**规范第 4 节, 对称举证。** 三类问题的 finding 与「缺失必要的处理」的 finding 都要举证:

- 报三类问题中的任何一类, 都要写明核对过的来源范围。重复校验还要写明已核对的全部调用点与公开接口, 以及上游校验覆盖了哪些调用路径。
- 报「缺失必要的处理」要给出一条可达的受支持用法。
- 依据不全的不进分级, 按规范第 5 节处理。

**规范第 5 节, 可达性三分。** 按核对结果分三档。两种候选各有一列处置, 方向相反, 不能套用另一列:

| 核对结果 | 「不可达的防御」候选 | 「缺失必要的处理」候选 |
|---|---|---|
| 可达, 且写明依据 | 不报 | 报, 按对称分级 |
| 不可达, 且写明依据 | 报, 按对称分级 | 不报, 也不要求补处理 |
| 无法判定 | 不分级, 不计入判定, 也不影响 `coverage_complete`。评审侧只提一条澄清提问; 审计侧 (含 Agent 作为审计席位时) 不进 issues, 也不写进 pending | 同左 |

- 「无法判定」与「未能核完」分开: 来源材料取不到或核对不了, 属于「无法判定」。没来得及核对, 属于「未能核完」: 审计席位写进 pending, 评审侧写进提问小节并注明未核。审计席位的输出契约里 pending 非空即强制 REVISE, 所以「无法判定」不能借 pending 表达。
- 另两类不走三分: 单次使用的抽象看调用点数、实现数与 Spec 是否列出第二处; 重复校验看上游是否已校验且覆盖全部调用路径。依据不足时同样不报: 审计侧同样留痕 (计入「无法判定 N 项」那一行), 评审侧同样只提问、不分级。
- **Critical 候选不走三分** (DEC-12): 数据丢失风险、安全漏洞、功能损坏这类候选, 即使说不出触发它的受支持用法, 也不因「无法判定」被降级或丢弃。评审侧与审计侧对称, 都按既有 Critical 档报告, 有 Critical 即 FAIL, 评审侧的阻塞语义不变; issue 正文或 `failure_scenario` 开头写「可达性未核实」。本规范的可达性限定与三分只约束 Critical 以下的 finding。
- 与「数据可用性」(10CG/Aria#54) 的边界: 「数据可用性」约束的是被审对象里关于历史、外部、环境数据及其前置的断言 (spec 里的, 或实现所依赖的); 本规范约束的是对被审代码可达性的判定。来源材料取不到属于「无法判定」, 不触发「数据可用性」的 REVISE / FAIL。
- 留痕: 「无法判定」不进机读的 findings 与 pending, 但要在报告里留痕 (落点见规范第 7 节), 让人能区分「核对过、不报」与「判不了、不报」。

**规范第 6 节, DRY 与可扩展性的适用范围。** DRY 与可扩展性都只对「重复出现」提要求: 代码里已有两处, 或 Spec、tasks 明确列出第二处。单次使用的抽象不因 DRY 或可扩展性成为优点。

**规范第 7 节, 落点约定。** 机读 finding 与两侧报告怎么写类别名、核对范围、风险标注与留痕:

- audit-engine 的机读 finding 字段固定 (severity、type、category、scope、file、failure_scenario、line), 条目不新增字段; 顶层只允许多一个作展示的 `undetermined` 数组 (见下面的留痕)。
  - `scope` 以受影响的模块或文件开头, 与既有约定 (affected module or file) 一致, 形如 `src/cache/redis.ts#get 不可达的防御`: 文件路径, 可带 `#符号`, 再接类别名。不写行号, 行号只写 `line` 字段, 这样作者改动上方代码时比较键不变。同一处的同一问题跨轮保持同一写法。
  - `category` 按规范第 3 节的表取值。
  - 核对范围写在 `failure_scenario` 开头, 字面固定为 `核对: `, 后接核对过的来源与调用点, 例如 `核对: 文档示例, 公开接口, 调用点 3 处; 真实数据不适用; ...`。
  - Critical 候选的 `failure_scenario` 开头写 `可达性未核实`。
- agent-team-audit 自身的报告格式 (`category` 是自由文本标签, 另有 `affected_file` 与 `description`, 按 category 加 affected_file 去重) 里: 类别名就是 `category` 标签; `affected_file` 写成 `路径#符号`, 避免同文件多处同类问题被去重并成一条; 核对范围与「可达性未核实」写在 `description` 开头。
- 评审侧报告: 类别名作 issue 标题, 核对范围作正文第一行; Critical 候选的正文第一行写「可达性未核实」。
- 留痕按返回形态各有落点, 都只作展示, 不计入判定:
  - Markdown 报告 (评审报告, agent-team-audit 的单轮席位报告): 评审侧把「无法判定」写进「提问 (不计入判定)」小节; 审计席位在报告正文「审计结论」里记一行「无法判定 N 项 (不计入判定)」; 编排方在聚合报告的正文 (yaml 结构之外) 把各席的这类行汇总成一行。
  - 机读 JSON 报告 (audit-engine 执行器契约, 席位只返回 JSON、没有正文): 顶层加一个只作展示的 `undetermined` 数组, 每项一句话说明判不了的是什么; 不写进 findings 与 pending。执行器契约允许顶层保留附加字段, 它们不产生票。
<!-- defense-balance:criteria END -->

---

## 输出示例 / Output Example

### 示例 1: Phase 1 FAIL

```
## Phase 1: 规范合规性检查

**判定**: FAIL

#### 阻塞问题 (Blocking Issues)

1. **计划功能缺失**
   - 文件: `src/auth/password-reset.ts`
   - 缺少: 密码强度验证
   - 为什么重要: 安全要求
   - 如何修复: 添加强度验证逻辑

**审查终止**: 请修复上述问题后重新提交。
```

### 示例 2: Phase 1 PASS + Phase 2 PASS_WITH_WARNINGS

```
## Phase 1: 规范合规性检查

**判定**: PASS
所有检查点通过，继续 Phase 2...

## Phase 2: 代码质量检查

#### 优点
- 清晰的架构设计
- 环境故障处理: I/O 失败时明确报错，不静默吞掉

#### 问题

##### Important (应该修复)
1. CLI 缺少帮助文本
2. 日期验证缺失: 用户经命令行 `--since` 传入的无效日期静默返回无结果 (`--since` 是文档约定的公开接口)

##### Minor (建议修复)
1. 缺少进度指示器

#### 评估
**是否可以继续?**: 需要修复
**理由**: 核心实现可靠，Important 问题容易修复
```

---

## Agent 模板 / Agent Template

审查模板位于: `code-reviewer.md`

```
占位符变量 / Placeholders:
  {WHAT_WAS_IMPLEMENTED}  - 实现描述
  {PLAN_OR_REQUIREMENTS}  - 计划参考
  {BASE_SHA}               - 起始 SHA
  {HEAD_SHA}               - 结束 SHA
```

---

## 相关文档 / Related Documentation

| 文档 | 路径 / Path |
|------|------------|
| Agent 定义 | `aria/agents/code-reviewer.md` |
| Superpowers 参考 | https://github.com/obra/superpowers/blob/main/skills/requesting-code-review/SKILL.md |
| Superpowers 模板 | https://github.com/obra/superpowers/blob/main/skills/requesting-code-review/code-reviewer.md |
| 对比分析 | `docs/analysis/aria-vs-superpowers-comparison.md` |
| OpenSpec 提案 | `openspec/changes/superpowers-two-phase-review/proposal.md` |

---

## FAQ

### Q: 什么时候必须请求代码审查？

**A**: 在以下场景必须请求审查：
- subagent-driven development 中每个任务完成后
- 完成主要功能后
- 合并到主分支前

### Q: Phase 1 FAIL 后可以继续吗？

**A**: 不可以。Phase 1 FAIL 意味着有关键缺失，必须修复后重新提交审查。这是为了确保问题在复合前被捕获。

### Q: Minor 问题可以忽略吗？

**A**: Minor 问题不影响继续，但建议记录下来稍后处理。积累的 Minor 问题可能成为技术债务。

### Q: 可以直接调用 aria:code-reviewer Agent 吗？

**A**: 可以，但建议通过本 Skill 调用，以确保正确的参数传递和上下文准备。

---

**版本**: 1.0.0
**创建日期**: 2026-02-06
**维护**: Aria 项目组
**许可**: MIT
