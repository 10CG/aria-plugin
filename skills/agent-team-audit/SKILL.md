---
name: agent-team-audit
description: |
  Agent Team 集体审计（实验功能）。
  在关键节点触发多 Agent 协同审查，检测版本不一致、安全漏洞、架构违规等问题。

  默认关闭，需在 .aria/config.json 中启用 experiments.agent_team_audit。
experimental: true
user-invocable: false
disable-model-invocation: true
allowed-tools: Read, Glob, Grep, Bash
---

# Agent Team 审计 (Agent Team Audit)

> **版本**: 1.1.0 | **状态**: 实验性 (Experimental)
> **创建**: 2026-03-18 | **更新**: 2026-06-21 (#145 项目级 agent 增补: step 3 拆 3a 基线/3b capabilities 增补)

---

## 实验声明

此 Skill 为**实验功能**，默认关闭。首次启用时会显示以下提示：

```
⚠️ 实验功能: Agent Team 审计
此功能正在验证中，行为可能在后续版本变更。
启用方式: .aria/config.json → experiments.agent_team_audit: true
```

---

## 配置 (config-loader)

通过 `.aria/config.json` 控制，参见 [config-loader](../config-loader/SKILL.md)。

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `experiments.agent_team_audit` | `false` | 启用/关闭审计 |
| `experiments.agent_team_audit_points` | `["pre_merge"]` | 触发点列表 |

---

## 审计触发点

详细定义见 [references/audit-points.md](./references/audit-points.md)。

| 触发点 | 位置 | Agents (固定基线 + 项目级增补) | 阻塞性 |
|--------|------|--------|--------|
| `pre_merge` | C.2 合并前 | Tech Lead + Code Reviewer + Knowledge Manager (+ 项目级增补, 见 step 3b) | Critical 阻塞 |
| `post_implementation` | B.2 完成后 | QA Engineer + Code Reviewer (+ 项目级增补, 见 step 3b) | Critical 阻塞 |
| `post_spec` | A.1 完成后 | Tech Lead + Knowledge Manager (白名单空, 通常纯基线) | 非阻塞 (建议性) |

> **项目级增补 (#145)**: 除固定基线外, `.aria/agents/` 中 capabilities 命中该检查点"增补白名单"的项目专属 agent 会被加入审计批次 (step 3b)。详见 [agent-selection-matrix.md](./references/agent-selection-matrix.md)。`.aria/agents/` 空 / 无命中 → 纯基线 (零回归)。

---

## Issue Severity 分级

```yaml
Critical (阻塞):
  - 数据丢失风险
  - 安全漏洞
  - 版本号不一致
  - 架构规则违反

Major (记录但不阻塞):
  - 测试覆盖不足
  - 文档过时
  - 代码规范违反
  - 不可达的防御
  - 单次使用的抽象
  - 对已定论内容的重复校验

Minor (仅建议):
  - 排版问题
  - 命名建议
  - 优化机会
  - 三类问题的琐碎实例
```

### 防御平衡判据 (内联副本，与 standards 逐字相同)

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

## Verdict 判定

详细格式见 [references/verdict-format.md](./references/verdict-format.md)。

```
verdict = PASS               如果: 0 Critical + 0 Major
verdict = PASS_WITH_WARNINGS  如果: 0 Critical + >=1 Major
verdict = FAIL               如果: >=1 Critical (任一 Agent)

FAIL 阻塞: pre_merge, post_implementation
FAIL 不阻塞: post_spec
```

---

## 问题去重算法

```
1. 收集所有 Agent 的 issues 列表
2. 对每个 issue 提取: {severity, category, affected_file}
3. 两个 issue 被视为相同当: category 相同 且 affected_file 相同
4. 去重后标注: "发现者: Agent A, Agent B" (交叉验证证据)
5. 最终报告中同时展示去重后列表和各 Agent 原始发现数
```

---

## 并发控制

```yaml
max_parallel_agents: 2    # 默认值, 可在 config.json 中覆盖
hard_cap: 3               # 不可超过

超时策略:
  single_agent: 120s      # 单 Agent 超时
  overall: 300s            # 整体超时
  on_timeout: skipped      # 超时标记为 skipped, 不视为 FAIL

规则:
  - 调用方 (phase-b/c) 不应在其他 subagent 运行时触发审计
  - 超时 Agent 标记为 skipped, 不阻塞其他 Agent
  - 529 错误时等待 30s 后重试一次, 仍失败则 skip
```

---

## 输出格式

> **"Agents 参与: N/N" 分母语义 (#145)**: 分母 = **当次实际批次总数 = 固定基线 + 项目级增补之和** (非固定基线数)。无项目级增补时分母 = 基线数 (下方纯基线示例 3/3 不变)。增补 agent 在列表中标注来源 `(项目级)`。

> **落点约定 (判据见「Issue Severity 分级」下的内联判据块, 规范第 7 节)**: 三类问题 (不可达的防御、单次使用的抽象、对已定论内容的重复校验) 的类别名就是 `category` 标签; `affected_file` 写成 `路径#符号`, 避免同文件多处同类问题被去重并成一条; 核对范围与「可达性未核实」写在 `description` 开头。

> **「无法判定」的留痕**: 审计席位在报告正文「审计结论」里记一行「无法判定 N 项 (不计入判定)」; 编排方在聚合报告的正文 (yaml 结构之外) 把各席的「无法判定 N 项 (不计入判定)」行汇总成一行。这类行只作展示, 不计入判定。

### PASS (无项目级增补 — 纯基线)

```
╔══════════════════════════════════════════════════════════════╗
║                    AGENT TEAM AUDIT REPORT                    ║
╚══════════════════════════════════════════════════════════════╝

🎯 触发点: pre_merge
📊 Verdict: ✅ PASS

Agents 参与: 3/3
  ✅ Tech Lead — 0 issues
  ✅ Code Reviewer — 0 issues
  ✅ Knowledge Manager — 0 issues

总耗时: 45s
```

### PASS (含项目级增补 — #145 示例)

```
🎯 触发点: pre_merge
📊 Verdict: ✅ PASS

Agents 参与: 4/4   ← 分母 = 3 基线 + 1 增补
  ✅ Tech Lead — 0 issues
  ✅ Code Reviewer — 0 issues
  ✅ Knowledge Manager — 0 issues
  ✅ shell-safety-auditor (项目级) — 0 issues   ← capabilities 含 security-audit, 命中白名单

总耗时: 58s
```

### PASS_WITH_WARNINGS

```
🎯 触发点: pre_merge
📊 Verdict: ⚠️ PASS_WITH_WARNINGS

Issues (去重后): 2
  ⚠️ [Major] 测试覆盖不足 — src/auth.ts
    发现者: Code Reviewer, QA Engineer
  ⚠️ [Major] 文档未更新 — docs/api.md
    发现者: Knowledge Manager

Agents 参与: 3/3
总耗时: 62s
```

### FAIL

```
🎯 触发点: pre_merge
📊 Verdict: ❌ FAIL (阻塞合并)

Issues (去重后): 3
  🔴 [Critical] 版本号不一致 — plugin.json vs VERSION
    发现者: Tech Lead, Knowledge Manager
  🔴 [Critical] 安全漏洞 — src/auth.ts (未验证 token)
    发现者: Code Reviewer
  ⚠️ [Major] 缺少 CHANGELOG 条目
    发现者: Knowledge Manager

Agents 参与: 3/3
总耗时: 78s

⛔ 合并已阻塞。修复 Critical 问题后重新审计。
```

---

## 执行流程

```
1. 检查 config: experiments.agent_team_audit == true?
   - false → 静默返回, 不执行审计
   - true → 继续

2. 确认触发点在 agent_team_audit_points 列表中?
   - 不在 → 静默返回
   - 在 → 继续

3a. 按触发点选择固定基线 Agent 组合 (见 agent-selection-matrix.md)

3b. 项目级 agent 增补 (#145, 见 agent-selection-matrix.md §step 3b 算法)
   - 读 .aria/agents/*.md frontmatter 的 capabilities (冷路径直读,
     .aria/cache/project-agents.json 仅可选加速; 不依赖 agent-router 先跑)
   - 取本检查点"增补 capabilities 白名单"
   - 项目 agent capabilities ∩ 白名单 ≠ ∅ → 加入本批
   - frontmatter 缺/非list/parse-fail → skip 该 agent (不阻断基线);
     空 list → 合法 (无命中)
   - .aria/agents/ 空 / 无命中 → 空集 → 纯基线 (零回归)

4. 并发启动 Agents (基线 + 增补, 受 max_parallel_agents 节流但不丢弃,
   增补 agent 排入后续 batch 串行跑)
   - 每个 Agent 独立审查, 输出 issues 列表

5. 收集结果, 执行去重算法

6. 计算 verdict

7. 输出审计报告

8. 如果 FAIL 且触发点阻塞性=true → 返回阻塞信号给调用方
```

---

## 相关文档

- [references/audit-points.md](./references/audit-points.md) — 审计触发点详细定义
- [references/agent-selection-matrix.md](./references/agent-selection-matrix.md) — Agent 选择矩阵
- [references/verdict-format.md](./references/verdict-format.md) — Verdict 格式规范

---

**最后更新**: 2026-06-21 (agent-team-audit-project-agent-augmentation #145: step 3 拆 3a 固定基线 / 3b 项目级 capabilities 增补 + 触发点表/输出格式分母同步)
