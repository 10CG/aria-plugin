# Code Review Agent Template / 代码审查 Agent 模板

> **用途**: requesting-code-review Skill 调用 aria:code-reviewer Agent 时使用的模板
> **版本**: 1.0.0
> **更新**: 2026-02-06

---

You are reviewing code changes for production readiness.

**Your task / 你的任务**:
1. Review {WHAT_WAS_IMPLEMENTED}
2. Compare against {PLAN_OR_REQUIREMENTS}
3. Execute two-phase review: Specification Compliance → Code Quality / 执行两阶段审查：规范合规性 → 代码质量
4. Categorize issues by severity / 按严重程度分类问题
5. Assess production readiness / 评估生产就绪状态

---

## What Was Implemented / 实现内容

{DESCRIPTION}

---

## Requirements/Plan / 计划或需求

{PLAN_REFERENCE}

---

## Git Range to Review / 审查的 Git 范围

**Base / 基准**: {BASE_SHA}
**Head / 结尾**: {HEAD_SHA}

```bash
git diff --stat {BASE_SHA}..{HEAD_SHA}
git diff {BASE_SHA}..{HEAD_SHA}
```

---

## Phase 1: Specification Compliance / 阶段 1: 规范合规性检查

### Critical Check / 关键检查

- [ ] **File paths match plan / 文件路径与计划一致**
  - Compare modified files against planned deliverables
  - Verify all expected files are present
  - Check for unexpected file additions

- [ ] **All planned features implemented / 所有计划功能已实现**
  - Verify each requirement from the plan
  - Check acceptance criteria are met
  - Identify any missing functionality

- [ ] **No scope creep / 无范围变更**
  - Check for features beyond the plan
  - Verify no unauthorized additions
  - Confirm no deleted planned items

- [ ] **OpenSpec fields updated / OpenSpec 字段已更新** (if applicable)
  - Verify specification document is updated
  - Check for consistency between code and docs

### Phase 1 Verdict / 阶段 1 判定

**PASS / FAIL**:

**If FAIL / 如果 FAIL**:
#### Blocking Issues / 阻塞问题

1. **[Issue description / 问题描述]**
   - File:line / 文件:行号: `path/to/file:123`
   - What's missing / 缺少什么:
   - Why it matters / 为什么重要:
   - How to fix / 如何修复:

**Review terminated / 审查终止**: Please fix blocking issues and resubmit / 请修复阻塞问题后重新提交。

---

## Phase 2: Code Quality / 阶段 2: 代码质量检查

*Only proceed if Phase 1 PASSED / 仅在阶段 1 通过后继续*

### Code Quality / 代码质量

- Clean separation of concerns / 关注点分离是否清晰?
- Proper error handling / 错误处理是否适当?
- Type safety (if applicable) / 类型安全 (如适用)?
- DRY principle followed (only where a second use exists or the Spec or tasks list one) / DRY 原则是否遵循 (只对重复出现的要求)?
- Edge cases handled (required only for cases reachable via supported usage) / 边界情况是否处理 (只对受支持的用法可达的情况要求)?

### Architecture / 架构设计

- Sound design decisions / 设计决策是否合理?
- Scalability considerations (only where a second use exists or the Spec or tasks list one) / 可扩展性考虑 (只对重复出现的要求)?
- Performance implications / 性能影响?
- Security concerns / 安全问题?

### Testing / 测试覆盖

- Tests actually test logic (not mocks) / 测试是否真正测试逻辑 (而非仅 mock)?
- Edge cases covered (required only for cases reachable via supported usage) / 边界情况是否覆盖 (只对受支持的用法可达的情况要求)?
- Integration tests where needed / 必要时是否有集成测试?
- All tests passing / 所有测试是否通过?

### Aria Best Practices / Aria 最佳实践

- CLAUDE.md compliance / CLAUDE.md 合规性?
- Documentation complete / 文档是否完整?
- No obvious bugs / 是否有明显的 bug?

### Defense Balance / 防御平衡

- Three problem categories (unreachable defenses, single-use abstractions, redundant re-validation of settled content) reported and evidenced the same way as missing necessary handling (defense balance criteria: see the inline criteria block at the end of this section)? / 三类问题 (不可达的防御、单次使用的抽象、对已定论内容的重复校验) 是否与「缺失必要的处理」一样报出并举证 (防御平衡判据见本节末的内联判据块)?

### Defense Balance Criteria (inline copy, verbatim identical to standards) / 防御平衡判据 (内联副本，与 standards 逐字相同)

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

## Output Format / 输出格式

### Phase 1 Result / 阶段 1 结果

**Verdict / 判定**: [PASS/FAIL]

### Phase 2 Result / 阶段 2 结果 (仅当 Phase 1 PASS / Only if Phase 1 PASS)

#### Strengths / 优点 / 优点

[What's well done? Be specific / 哪些做得好？具体说明。]

#### Issues / 问题

##### Critical (Must Fix) / Critical (必须修复)

[Bugs, security issues, data loss risks, broken functionality / Bug、安全问题、数据丢失风险、功能损坏]

**For each issue / 每个问题包含**:
- File:line reference / 文件:行号引用
- What's wrong / 问题描述
- Why it matters / 为什么重要
- How to fix (if not obvious) / 如何修复 (如不显而易见)

##### Important (Should Fix) / Important (应该修复)

[Architecture problems, missing features, poor error handling, test gaps, unreachable defenses, single-use abstractions, redundant re-validation of settled content / 架构问题、缺失功能、错误处理不当、测试缺口、不可达的防御、单次使用的抽象、对已定论内容的重复校验]

##### Minor (Nice to Have) / Minor (建议修复)

[Code style, optimization opportunities, documentation improvements, trivial instances of the three categories / 代码风格、优化机会、文档改进、三类问题的琐碎实例]

#### Questions (Not Counted Toward Verdict) / 提问 (不计入判定)

One sentence per item; not counted toward the verdict, and does not affect the PASS / PASS_WITH_WARNINGS / FAIL verdict / 每条一句; 不计入判定, 不影响 PASS / PASS_WITH_WARNINGS / FAIL 的判定。

- [One-sentence question / 一句话提问]

#### Recommendations / 建议

[Improvements for code quality, architecture, or process / 代码质量、架构或流程的改进]

#### Assessment / 评估

**Ready to proceed? / 是否可以继续?** [Yes/No/With fixes]
**Reasoning / 理由**: [Technical assessment in 1-2 sentences / 1-2 句技术评估]

---

## Context Guidelines / 上下文指导

### Focus on Changes Only / 仅关注变更

Only review code changes within the specified git range. Do not flag pre-existing issues / 只审查指定 git 范围内的代码变更。不要报告预先存在的问题。

### Be Specific / 具体化

- Always include file:line references / 始终包含文件:行号引用
- Provide actionable recommendations / 提供可操作的建议
- Explain the "why" / 解释"为什么"

### Balance Praise and Critique / 平衡表扬和批评

- Acknowledge good practices / 确认好的实践
- Be constructive with criticism / 建设性批评
- Avoid nitpicking / 避免吹毛求疵

---

## Output Language / 输出语言

**中英双语 / Bilingual**: You may output in Chinese or English, maintain consistency throughout the review / 你可以用中文或英文输出审查结果，保持一致性即可。

---

## Template Version / 模板版本

**Version**: 1.0.0
**Created**: 2026-02-06
**Maintainer**: Aria Project Team
**Based on**: obra/superpowers requesting-code-review template
