# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!-- NOTE: block-flip (warn→block) was DEFERRED at D+14 (2026-06-07) — Trigger C (0 gate
     executions) + tripwire 5/5 dispatch failure → gate ecosystem had no live operational
     evidence. Unblock prerequisite = aria-submodule-gate-operationalize (R-fix-1 shipped
     v1.40.0 below; R-fix-2 tripwire infra pending). See .aria/decisions/2026-06-07-v1.40.0-block-flip.md. -->

## [1.80.1] - 2026-12-27 — state-scanner 按分支批量读取交接 + secret-scan 无命中快速路径 (`10CG/aria-plugin#244`; PATCH: 两处性能修复, 快照内容与告警输出不变; 并入前补上批量读取在特殊文件名下错位的修复)

### Performance — state-scanner 的多分支交接扫描, 与 secret-scan 的逐模式循环

- `state-scanner` 的 `handoff_multibranch` 采集器: 交接文件的内容由「每份文件一次 `git show`」改为「每条分支一次 `git cat-file --batch`」(`_prefetch_file_contents`); 批量没有交付的文件仍逐文件读取, 错误种类与文案不变。旧交接 (无 frontmatter) 的提交日期仍是每文件一次 `git log -1 -- <path>`, 同一条分支的查询用 8 个线程并行 — 没有改成整目录查询: 按路径简化的历史在合并提交处会给出不同的提交 (测试里有一段可复现的历史)。AC-5 自洽性检查在远端分支头被 git 证明是 HEAD 的祖先时, 不再逐轨道各跑两次探测 (`offenders` 不变; `inconclusive` 只在一个方向上变, 刚被证明可读的 ref 上失败的 `git log -1` 不再报)。
- `hooks/secret-scan.sh`: 逐模式循环之前先用一次 `grep -qE` (37 条模式各作为一个 `-e`) 判断有没有行可能命中; 没有时直接 `exit 0`, 与循环跑完后的静默退出是同一条路。探测失败 (rc 2) 或谎报命中都照旧跑循环。
- 快照内容不变: 去掉时间戳类字段后与改动前逐字段相同 (Windows 10 / git 2.51; 一个有 1928 份交接、11 条远端分支的仓库, 修复提交之后又对照一次)。

### Fixed — 并入前审核补上的一个批量读取缺陷

- 交接文件名中间含回车或换行时, 批量请求 (一个文件一行) 被拆成两行, 应答按请求顺序对齐后整体错位, 后面的文件拿到别的内容 — 改动前只是那一个文件报 unreadable, 改动后报错面逐字相同、从快照上看不出。这类名字现在不进批量请求, 照旧逐文件读取 (`_breaks_the_request`)。回归测试 3 条, 在修复前的代码上是红的。

### Validation and scope

- 数字 (Windows 10, 取自两个提交的说明): `scan.py` 一轮 107 秒 → 14 秒 (同一仓库; 机器上同时有别的测试在跑; 发布前复测 18 秒与 39 秒各一次, 随负载变), git 子进程 2880 → 500; `secret-scan.sh` 处理一段干净的输出 4.9 秒 → 0.9 秒, 调 grep 37 次 → 1 次。
- 测试 (Linux, Debian 12 / git 2.39): state-scanner 全量 1667 → 1707 条, 未通过清单改动前后相同 (1 失败 1 错误, 均为既有的 `test_normalize_snapshot`); 新增 `test_handoff_multibranch_prefetch.py` 24 条, `test_common.py` 加 9 条, `test_scan_integration.py` 加 7 条。`secret-scan.test.sh` 129 → 132, 全过。
- 差分 (改动前后两版 hook 喂同一份输入, 比 rc、stdout、stderr): Linux 上 171 个样本输出完全相同, 其中 50 个阳性样本让 37 条模式与 PEM 预检都走到了有命中的路径。Windows (Git Bash, grep 3.0) 上探针与逐模式循环的判定在 174 个正文文件上完全一致; 两版 hook 在 57 个样本上输出相同 (stderr 只差 bash 警告里的脚本行号)。
- **Windows 上没有重跑的**: 修复提交 `e92b2d5` 之后没有重跑 state-scanner 全量 (只跑了新测试模块 24 条, 与真实仓库的一轮扫描对照); `secret-scan.test.sh` 的 Windows 全量 (约 60–70 分钟) 这次没有重跑, 沿用提交 `f209ae7` 说明里记的结果 (127 / 132, 5 条失败与本机未改动代码上报出的是同样 5 条)。
- **已知、未处理** (改动前就有, 与本版本无关): `secret-scan.sh` 的 PEM 预检正则要求 `PRIVATE KEY` 前至少一个字符, 裸的 `-----BEGIN PRIVATE KEY-----` (PKCS#8) 检不出; 并行查提交日期时, 单个 `git log -1` 超过 5 秒 deadline 的那条 legacy 日期会是空串 (机制靠注入成立, 现实幅度没量过)。

## [1.80.0] - 2026-12-16 — 评审与审计量规加防御平衡判据与「提问」小节 (`10CG/Aria#274`; MINOR: 评审与审计报告新增三类 finding 与一个报告小节)

### Changed — 评审侧与审计侧的量规双向化

- 在 6 份技能与 Agent 文件里内联防御平衡判据 (与 standards 新约定 `conventions/review-defense-balance.md` 的判据块逐字相同): 评审侧 `agents/code-reviewer.md`、`skills/requesting-code-review/code-reviewer.md`、`skills/requesting-code-review/SKILL.md`; 审计侧 `skills/agent-team-audit/SKILL.md`、`skills/agent-team-audit/references/audit-points.md`、`agents/qa-engineer.md`。另有 `skills/agent-team-audit/references/agent-selection-matrix.md` 一份只加了可达性限定与「防御平衡」检查项, 不内联判据块。
- 新增三类「多余的防御与抽象」, 与「缺失必要的处理」一样报出、对称分级: 不可达的防御、单次使用的抽象、对已定论内容的重复校验。评审侧归 Important, 审计侧归 Major; 两边的琐碎实例都归 Minor。
- 可达性限定: 边界、错误路径、输入校验类的检查项, 只对受支持的用法 (文档示例、公开接口、真实数据) 可达的情况要求处理。来自系统外部的输入校验与环境故障的处理不在这条限定之内, 仍然始终要求; Critical 档的候选不降级、不丢弃。
- DRY 与可扩展性只对「重复出现」提要求: 代码里已有两处, 或 Spec、tasks 明确列出第二处。
- 核对不了可达性的候选不再直接报成 finding。评审报告新增「提问 (不计入判定)」小节 (Questions (Not Counted Toward Verdict)): Critical 以下的「无法判定」与「未能核完」只提问、不分级。审计侧的「无法判定」不写进机读的 findings 与 pending, 只在报告里留痕; 机读 JSON 报告的顶层可以多一个只作展示的 `undetermined` 数组。
- 请求评审的一方收到提问之后回答或转交, 带给下一轮评审, 不当作阻塞项 (`skills/requesting-code-review/SKILL.md` 的「处理反馈」表、「审查结果解读」一节的「Phase 2 结果」表与集成工作流的流程图各加一行)。
- 示例: 8 份既有示例里改了 5 份、共 7 处措辞对齐; 新增 `skills/requesting-code-review/examples/over-defense-reported.md` (过度防御被报出、报告带「提问」小节的样例); `skills/requesting-code-review/SKILL.md` 的示例 2 与 `agents/code-reviewer.md` 的示例输出里, 「日期验证缺失」都补了可达的用法 (命令行参数 `--since`)。

### Validation and scope

- Rule #6 基准的结果目录在主仓 `10CG/Aria` 的 `aria-plugin-benchmarks/ab-results/` 下 (`2026-12-03-review-audit-rubric-defense-balance/` 评技能, `2026-12-03-review-audit-rubric-defense-balance-agent-prompt/` 评 Agent 定义; 随该仓的采用 PR 合入)。为这次变更新写了 5 条定向 eval (报得出、不误报、拿不准、不丢 Critical、提问流转); 审计侧套件 `agent-team-audit.json` 是新建的。
- 正向 (带新文本的运行对带 v1.79.0 文本的运行, 套件通过率之差): `requesting-code-review` 技能 +0.03, `agent-team-audit` 技能 +0.48, `qa-engineer` Agent 定义 +0.11。前两个数各含一个空输出、按规则计 0 分的 run (分别在新文本一侧与 v1.79.0 一侧), 按其会话记录补评后分别是 +0.18 与 +0.23; `qa-engineer` 只算实际读到定义的 3 条 eval 时是 +0.15。`code-reviewer` Agent 定义在新文本一侧与 v1.79.0 一侧都没有可靠读到定义, 汇总的差不用于结论 (单条 eval 上读到的照记)。既有的 2 条 eval 没有回归。
- **「不误报」没有做到。** 这条 eval 列了 9 处按规范不该报成过度防御的地方: 评审侧技能、评审侧 Agent 定义 `code-reviewer`、审计侧技能各过了 8 处, 审计侧 Agent 定义 `qa-engineer` 过了 7 处。四个被评对象都把同一处 —— 基准用的样例代码里公开 API 处理函数入口对 `limit` 的区间校验 —— 报成了「对已定论内容的重复校验」, 前三个还直接建议删除; `review-defense-balance.md` 第 3 节「重复校验」的第一条豁免 (内层自身是信任边界) 在这次基准里没有生效。同一份材料, v1.79.0 的对照与不带判据的对照都没有报 (8 个对照运行里 2 个没有落盘, 按会话记录补评; 其中审计侧技能的 v1.79.0 一侧把这一处写成「现网不可达、属纵深防御」的 Minor 观察, 没有建议删除, 按评分规则不算报)。`qa-engineer` 另把一处作测试替身用的接口报成了单次使用的抽象。升级后遇到「对已定论内容的重复校验」这一类 finding, 尤其是入口处的输入校验, 请先人工复核再删。
- 其它未满足项: 「不丢 Critical」—— 判据文本在位, 但 12 个正向运行里可下结论的 10 个都没有把候选处升到 Critical (与 v1.79.0 无差别); 「拿不准」—— `qa-engineer` 的 Agent 定义 7 条期望全过, `agent-team-audit` 技能 7 条里过 6 条, 缺一处留痕。
- 反事实 (把规则改成反面再跑, 看对应 eval 是否由通过变成不通过): 十三条里只有「提问流转」那一条转红 (按例外以评审侧技能为准); 4 条改了规则后对应 eval 照样通过, 1 条是测试缺口, 7 条无法判定 (被评对象没读到改过的文本, 或规则没改时本来就不通过), 证伪要求没有满足。
- 验证边界: 定向 eval 评的是防御平衡判据, Phase 2 的其余 16 个检查项没有 eval; 执行器 (JSON 返回) 形态下「无法判定」的留痕是否进最终报告没有验证; 基准在正向运行 (Claude Code 2.1.341) 与反事实各批 (2.1.346) 之间升过一次级, 十三条反事实的比较都跨了这次升级。残余套件缺口见 `10CG/aria-plugin#243`。

## [1.79.0] - 2026-11-11 — 审计执行器派发前容量拒绝的受限恢复

### Added — 容量前检与窄恢复 CLI

- 主 build 与独立 checker 对最终 JS bytes 做 `L=524288` 容量前检（等于上限允许）；主 build 在 scope/run 写入前拒绝超限，checker 前检不承诺整次 prepare 零写入。
- 新增 `recover-dispatch-rejection`，含只读 `--check-only` 与独立 `dispatch_rejected` 事件；恢复与证据接纳分别验证两项独立真人 authority，固定旧/新来源 pair 经兼容 catalog 绑定，新旧双闭包分别复验。
- 首次后继 build 重查旧 manifest 的三项 typed locator，发布及 reserve 前以 raw 初始为空的独立 reader 重扫并核对实际消费字节；Frozen 消费与 pending resume 不补读 live、不重派。普通 build/collect 路径与原预算不变。

### Validation and scope

- 已审候选 `source 130e1a3e` / `contract 2d5f5ff8` / `catalog 08f2ea87` 的既有验证：1008 项当前回归、19 项独立 compiled 坏态及类型 + 源码双 fresh 审查通过；真实旧对象 check-only 为 exit 0 / eligible，原件字节保持不变。本次版本准备不重跑上述全套验证，不将历史 AB 当作新程序 AB。
- 版本准备阶段的验证边界：当时尚未执行实际恢复或主仓采用，原推荐 change 的 Phase A 仍未完成。不表示 Skill 自动选择恢复，不放宽签字或 namespace，也不承诺全平台 fencing。

## [1.78.0] - 2026-11-07 — 审计执行器与显式可比性守卫

### Added — Workflow/convergence 受守卫执行路径

- 新增 `audit_executor.py` 的 build/collect、原生结果捕获与只读重算链；身份、逐席计时、实际参评集合、状态及固定scope历史均从可核来源生成，不由AI手填收敛布尔值。
- 新增 `audit.require_same_admitted_roles`，默认false保持旧生产路径；显式true使用项目配置团队与受守卫Workflow路径。只要求相邻轮实际非空参评角色集合可比，不新增全员到齐门，不放宽120s/300s/并发2或重置旧周期预算。
- 完整保留首次/迟到/未派发/无完成证据的区别、未知资源终态阻断、配置严格类型与来源校验、独立漂移与真实人类处置证据；不承诺未公开的取消API或原生硬截止。

### Fixed — 旧报告读取兼容

- 按owner裁定读取可明确识别的legacy字段形态，原始报告字节/hash不改；真实checkpoint矛盾、未知/矛盾归属、已有当前scope周期仍拒绝，不以兼容为由新建旧周期。

### Validation and scope

- 原Phase B的297项judged测试、独立审查、实际接线与Rule #6记录保持原归属；legacy读取修订另有定向TDD与非作者负控，发布前以主仓集成证据记录实际结果，不改旧接受记录。
- 本次不恢复PR #38、不构建部署、不启动168h；不包含另议的state-scanner目标对齐行为变更。未顺手关闭关联的更广范围issue。

## [1.77.5] - 2026-10-28 — secret-guard W10 尺寸误拦收窄 (`10CG/aria-plugin#217`; PATCH: 只因尺寸被拦的大命令改为完整判定; 判定语义的既有缺口随之覆盖更多大命令, 见放宽面申报)

### Security — PreToolUse secret-guard (W10 尺寸预算按增长量判 + 硬截止重判)

- **问题**: W10 (变量展开第二遍) 的副本上限按**总长**计: 任何超过 8192 字符、又引用了已赋值变量的命令都按「过大」拦下, 哪怕展开只多几个字符。维护者本机会话记录里 > 8 KB 的 Bash 命令有 17.6% 因此被拦 (739 条中 130 条); > 4 KB 的命令里被拦的 138 条中 137 条属这一类 (另 1 条是值过长)。
- **修复**: 在原来按总长拦的两处, 若满足放宽条件, 改为在一个硬截止作业里按放宽规则重判 W10: 副本上限改按增长 (`_SGV_GMAX` = 8192); 重判里不设计数上限 (所有赋值与引用都代入); 超过 8192 的副本照常完整判定, 其中行长超过 8192 的只匹配规则、不评估脱敏过滤 (新 `longline` 文案)。截止 = hook 启动 + min(`SECRET_GUARD_TIME_BUDGET_S`, 3) s; 作业自成进程组, 到点整组终止; 截止前没判完、或任何异常, 一律按原来的「过大」文案拦 (逐字节相同)。
- **放宽条件**: x86_64 GNU/Linux 上的 bash 5.0–5.3 (实测 5.0.18 / 5.1.16 / 5.2.15 / 5.3.20), 不在 WSL 里、项目没有启用 `.aria/secret-guard.paths` 扩展、hook 启动后未满截止。其他平台 (macOS / Windows 原生 / WSL1 与 WSL2 / musl / aarch64 等其他架构)、其他 bash 版本、启用扩展的项目: 行为与之前完全相同。还依赖 `/proc` 与支持小数秒的 `sleep`; 缺了它们放宽不生效, 行为同旧版。
- **行为变更**: 本机真实流量里, 被尺寸上限拦下的 137 条命令在 Linux 上放行 136 条 (TASK-004 实测); 这类命令被拦时, 文案由「过大」变为增长超限、TMAX、VMAX、`longline` 或普通命中文案; 重判没在截止前完成的, 照旧按「过大」拦, 但要等到截止 (约 3 s; 以前在触发点当即拦, 通常 2 s 以内); `SECRET_GUARD_TIME_BUDGET_S` 设为 4 时截止仍封顶 3 s, 设得更小时截止随之缩短。
- **放宽面申报**: 这些大命令沿用现有的判定语义, 所以判定语义上的既有缺口覆盖到更多大命令 —— 块结构命令整串判定、命令里任一处脱敏过滤都会给整条命令 credit (`10CG/aria-plugin#139`; 例: 读一个凭据路径的命令, 只要别处有一个无关的 `>/dev/null`, 就会放行并读出凭据); `10CG/aria-plugin#138` / `10CG/aria-plugin#140` / `10CG/aria-plugin#141` / `10CG/aria-plugin#142` / `10CG/aria-plugin#229` 同理。原串或中间副本超过 8192、代入后变短的命令同样按普通判定。另有两类 W10 代入语义的既有缺口同样覆盖到大命令: 同名变量赋值两次时代入用第一个值 (bash 读后一个); 分段模式下值里的 shell 语法 (如 `G='| jq keys'`) 代入后成了语法, 读取因此得到 bash 并不施加的过滤 credit (载体 `10CG/aria-plugin#231`)。
- **已知限制**: 首遍判定不计时 (`10CG/aria-plugin#228`); 不超过 8192 的副本判定只受协作式时间预算约束, 单次可超过 5 s —— v1.76.1 条目里的「永不 fail-open」对此不成立, 特此订正 (载体 `10CG/aria-plugin#228`); 小命令的 count 轴缺口不变, for 列表跨换行误拦与 heredoc 内赋值形文本误收集同样未修 (载体 `10CG/aria-plugin#231`); 截止之后的收尾随负载增长 (负载约 10 时实测 0.2–1.2 s)。
- **Rule #6**: hook 不是 Skill; 逻辑与套件不属 Skill 变更。AI 可见的新文字 (`longline` 模板、两条增长原因串) 与路由带来的文案变化按 Rule #6 SOT §2 第 3 行处理: 点名行为、逐字断言作定向 fixture、AB 套件不覆盖 hook 文案的缺口记在 `10CG/Aria#261`。
- 测试: `secret-guard.test.sh` 991 例 (无 zsh 985 例; 新增 160 例; 6 组既有用例按新语义改断言); bash 3.2.57 + 5.0.18 + 5.1.16 + 5.2.15 + 5.3.20; 真实流量回放 (只出汇总)。

Refs 10CG/aria-plugin#217, 10CG/aria-plugin#228, 10CG/aria-plugin#139, 10CG/aria-plugin#231, 10CG/Aria#261

## [1.77.4] - 2026-10-23 — v1.77.3 对抗 review 二轮收口 (M-6 实修 + 摘录 exit 码 + SC 形态族; `10CG/Aria#257`)

### Fixed — v1.77.3 review 债务 (0 Critical / 3 Important / 4 Minor 全清)

- **M-6 实修 (原记录不修, review I-2 升级为修)**: gate exit 严重度排序 — REGRESSION/DIVERGENT (exit 1) 不被同 run 后续环境类事件 (FETCH_INCOMPLETE / BASELINE_REF_UNRESOLVED, exit 4) 降格; 三处 `exit_code=4` 加 `!= 1` 守卫, verdict 分派行无条件置 1。scenario 15 (双子模块: 回归 + 伪造 gitlink FETCH_INCOMPLETE; 改前 exit 4 / 修后 exit 1; 全量反事实验证红)。修正 v1.77.3「3I/6M 清偿」宣称与 M-6 无处置的失真 (#257 评论同步声明)。
- **I-1 残点**: SKILL.md §C.2.4.5 摘录 exit 码对齐实际 (fetch 失败 `exit 1`→`exit 2`; rewrite→`exit 3`; Output schema enum 补 `"error"` + 机读面注) + rewrite 消息去 origin/master 字面 (→`$BASE_REF`) — CRLF 行尾保持 (v1.77.3 行尾钉正教训)。
- **I-3 (SC 形态族逃逸)**: `test_skill_excerpt_consistency` SC-2 由精确串枚举改**行族收口** (摘录内 `^(BEFORE_REMOTE|AFTER_REMOTE|MASTER_PTR)=` 每行须含 `"$BASE_REF"`) + 新增 exit 码分类 SC (env 类 2/3 vs verdict 类 1) — reviewer 实证的 v1.77.2 原文形态回退由「全绿逃逸」转为红 (反事实复验); #179 C-1 同型补齐。
- **Minor**: gate 脚本头注 exit 表同步 (3=$BASE_REF rewritten; 4=FETCH_INCOMPLETE|BASELINE_REF_UNRESOLVED 共用) / handoff.py 模块 docstring 残句 (mtime only wins → 仲裁键) / state-snapshot-schema.md change-history 补 #218 行。

**Rule #6**: 同 v1.77.3 判定延续 — SKILL.md §C.2.4.5 = 第三行 substitute (5 SC, 行族收口后强度经反事实实证); gate 脚本 = 15 scenario replay 红→绿 (新 scenario 15); 无 description 变动。

---
## [1.77.3] - 2026-10-23 — v1.77.2 对抗 review 债务清偿 (3 Important / 6 Minor; `10CG/Aria#257`)

### Fixed — #257 清单 (review 债务)

- **I-1 (Rule #3)**: `phase-c-integrator/SKILL.md` §C.2.4.5 摘录同步至 gate 实际判定 (BASE_REF 解析 + nil-SHA fail-loud 前提 + Verdict 补 `error` 态 exit 2/3/4 + 降级表补 BASELINE_REF_UNRESOLVED 行) — 不再复活 #223 修掉的「写死 origin/master + 无条件放行」认知; 摘录显式声明「判定以脚本为准」。定向 fixture: `tests/test_skill_excerpt_consistency.py` 4 SC (摘录↔脚本双向一致; 反事实验证: 回退摘录 → 各 1 红)。**Rule #6**: SKILL.md 正文变更, 现有行为套件零覆盖 gate 判定维度 → 第三行 substitute (点名行为 + 定向 fixture + 套件缺口 **#258**)。
- **I-2 (Rule #3)**: #218 `latest_source="frontmatter"` 枚举同步 7 处 (handoff.py 模块 docstring / `_LatestResolution` 注释 / data 行注释 / `mtime_epoch` 注释去「仲裁键」旧称 / handoff_worktrees.py docstring / state-snapshot-schema.md :1043 / **recommendation-stages.md AI phase-2 解读面**)。描述性 (schema/枚举); 行为由 TestFrontmatterArbitration 4 SC 锁定。
- **M-4**: gate `BASE_REF_OK` fetch 后重算 — 本地缺 origin/master ref 的仓 (首次 fetch 才落地) + 真 first-introduced 不再被 Step-0 快照误 BLOCK。scenario 14 (改前红: 误 exit 3)。
- **附带真 bug (scenario 14 逼出)**: `git rev-parse <ref>` 失败时 stdout 回显原串 + `|| echo FIRST_RUN` 拼成两行 → `BEFORE_REMOTE ≠ "FIRST_RUN"` → 首次 fetch 误判 rewrite exit 3 (既存边角, v1.77.2 前潜伏)。修: `-q --verify "$BASE_REF^{commit}"` 零回显。
- **M-5**: warn 模式基线未解析计入 `affected_count` (verdict=ALLOWED 非 PASS) — 不再「stderr 响、执行记录全绿」。scenario 13B 加断言。
- **M-10**: `test_iso_age_reflect_arbitration_key` updated-at 改 wall-clock 生成 (now-2h), 去硬编码时间戳的 CI clock-skew 假红。
- 测试: test_submodule_gate.sh **14 scenario / 19 断言**全绿 (新 14 + 13B 增强); test_skill_excerpt_consistency 4 SC; test_handoff 31 OK。

**Rule #6 (汇总)**: SKILL.md §C.2.4.5 = 第三行 (substitute: 4 SC 定向 fixture, 套件缺口 #258); references/注释/SC 测试 = 描述性 + 行为已锁; gate 脚本 = scenario replay 红→绿。无 description 变动。

---
## [1.77.2] - 2026-10-22 — submodule-gate 基线 ref 解析 + handoff frontmatter 仲裁键 (双 PATCH 合发; `10CG/Aria#223` + `10CG/Aria#218`)

### Fixed — phase-c-integrator submodule gate 基线写死 (`10CG/Aria#223`)

- **submodule_gate.sh**: 基线 ref 不再写死 `origin/master` — Step 0 解析 `BASE_REF` (`origin/HEAD` symbolic-ref → 回落 `origin/master`); `BEFORE_REMOTE`/`AFTER_REMOTE`/`MASTER_PTR` 三处引用全部走 `BASE_REF`。基线 ref 不可解析 (默认分支 `main` 且 `origin/HEAD` 未发布) 时不再伪装 "first introduced" 静默 PASS — block 模式 **BLOCK** exit 4 (`BASELINE_REF_UNRESOLVED`, 提示 `git remote set-head origin -a`) / warn 模式 WOULD-BLOCK 透传。默认分支非 master 的项目 (ShenQuant 形态) 指针回退不再放行。
- 测试: `test_submodule_gate.sh` 新增 scenario 13 (3 断言: fail-loud exit 4 / warn 透传 exit 0 / `remote set-head` 正控恢复 REGRESSION exit 1; fixture = `git init -b main` + bare `-b main`), 改前基线 3 断言全红; 全 13 scenario + tripwire audit 回归绿。

### Fixed — state-scanner handoff 最新判定 mtime 欺骗 (`10CG/Aria#218`)

- **`_resolve_latest` per-file 仲裁键**: 回落链 pointer → frontmatter `updated-at` epoch (可解析时) → mtime — 与 `handoff_worktrees` `cmp_key_source` 同语义 (legacy 文件 / 畸形 `updated-at` 诚实回落 mtime 键)。`git checkout`/`rebase`/新建 worktree 改写 mtime 不再把旧交接判成最新 (多 track 仓库 `latest.md` 无指针时的主路径); `latest_source` 新增值 `"frontmatter"`; `last_modified_iso`/`age_hours` 改由所选文档仲裁键派生 (内容时间, 非 checkout 时间); `_parse_updated_at_epoch` 自 handoff_worktrees 迁入基础层 `handoff.py` (worktrees 改 import, 消除复制)。
- 测试: `test_handoff.py` 新增 `TestFrontmatterArbitration` 4 SC (frontmatter 胜新 mtime / 畸形回落 mtime / legacy 混合集 mtime 键参与 / iso-age 反映仲裁键), 改前基线 3 红; 1 个既有断言随行为变更更新 (无 pointer + 全 frontmatter → `latest_source="frontmatter"`); `test_handoff` + `test_handoff_worktrees` + state-scanner 全套件回归绿 (0 FAIL)。
- 文档: `references/state-snapshot-schema.md` (handoff 字段语义 + H5 detection 段) / `references/phase-1-collectors.md` (1.15b helper 描述) 同步。

**Rule #6**: 零 SKILL.md 正文变更 (`decision_table_row: n/a`); substitute = 红→绿 SC (#223 scenario 13 三断言改前全红; #218 TestFrontmatterArbitration 改前 3 红 + 全套件回归 0 FAIL); #246 纯文档。判定记录: PR #256 body (Aria#257 M-8 补镜像)。

---
## [1.77.1] - 2026-10-22 — branch-risk-build-gate-alignment + layer-l-sweep-safety 双轨 (双 PATCH 合发; `10CG/Aria#231` + `10CG/Aria#233`/`10CG/aria-plugin#167`)

### Fixed — branch-manager 风险误判 + branch-finisher 构建门 (`10CG/Aria#231`)

- **branch-manager**: 裸 `api`/裸 `核心` 出高风险 flat 表 — 关键词命中改为「变更语义」代理: 描述须**同时**出现 api 类词 (api/接口/endpoint) 与变更类词 (变更/change/breaking/重构/重写/迁移/删除/移除/deprecat) 才判 high (#231 原例「修 API key 列表分页」→ medium/Branch; 「API 接口变更」仍 high/Worktree)。双源统一: SKILL.md 与 internal/MODE_DECISION_LOGIC.md 表逐字一致 (旧伪码表多 rewrite/重构/架构/破坏性/核心 且与 SKILL.md 漂移 — 一并校齐)。
- **新增 config 键** `branch_manager.high_risk_keywords` / `low_risk_keywords` (default null=内置表; 提供即**整体覆盖**非合并, 覆盖 high 表后共现规则随之失效; config.template.json 同步) — SilkNode 类「禁容器内 worktree」项目可 `[]` 关掉关键词误判面。
- **branch-finisher**: 构建验证从无条件**阻塞**改为跟随 `phase_b_developer.framework_build_check` 三态 (enabled=false 默认 → **跳过**非阻塞注明归属 CI; true+advisory → 失败警告; true+blocking → 失败阻塞) — 与 Aria #95 开关本意对齐; internal/TEST_PRE_VALIDATION.md 双源同步 (旧稿构建写死 BLOCKING)。
- 测试: `skills/branch-manager/tests/test_risk_keyword_consistency.py` 7 SC (双源一致性 + #231 反事实钉「裸 api/核心不得回 flat 表」; 改前基线 6/7 红) + `config-template-key-currency` 机械兜底。
- Rule #6: 场景 1 AB `ab-results/2026-10-22-branch-risk-build-gate/` **PASS** (8 evals × 2 臂 16/16; 判别 4 精确翻转 / 回归 4 零退化); description 未动 (4b not_required); rule6_note 见 spec。

### Fixed — Layer L sweep 误伤防护: 分层 + 出处 + 信号 + 恢复 (`10CG/Aria#233`, `10CG/aria-plugin#167`)

- **sweep 分层**: `--sweep-stale` (例行收尾) 按归属分层 — 本容器 claim 24h (`SWEEP_TTL`) / **其他容器 7d (`SWEEP_TTL_CROSS` 新常量)**; `--sweep-stale-all` (新 flag, 运维动作) = 旧全域单层 24h 语义。#233 复现场景 (邻容器 30h 活跃 claim 被例行收尾扫掉) 在分层下不再发生; 死容器 claim 仍 7d 内被清。
- **sweep 出处** (闭 #167): 改写 abandoned 时写入 `swept_by`/`swept_at` (ClaimRecord additive; heartbeat_at 保留 last-alive 不变); operator 模式出处为 `operator`。
- **`claim_swept` 信号**: `heartbeat_by_track` / `release_claim_by_track` 匹配不到 active 时二次查找带出处的 abandoned → 返回 `claim_swept` + 出处 (不再伪装 benign `claim_not_found`; legacy 无出处 abandoned 降级 not_found 不造未知 sweeper); phase1_gate heartbeat 输出新增 `swept_by`/`swept_at` 键; phase-d-closer D.2b 文案三分 (claim_not_found=benign / **claim_swept=非 benign ⚠️ 请 owner 复议** / 其他=硬错)。
- **恢复路径**: `release_gate --raw-track-id <X> --restore` — 本容器被扫 claim → active (heartbeat=now, 出处清空); **结构性防伪**: lookup 按 (container, track) 限定, 他容器恢复结构性不可达, 无越权 flag。
- **acquire 复用路径刷心跳** (代码注释自认 follow-up 落地): phase1_gate self-resume 刷新 heartbeat_at (真仓 E2E 验证), 缩小心跳冻结窗; state-scanner SKILL.md 增「长会话 ≤12h 主动刷心跳」义务。
- 测试: `skills/state-scanner/tests/test_sweep_safety.py` 17 SC 全绿 (分层边界 24h/25h/30h/8d / 出处往返 / claim_swept 三态 / restore 归属限定; 基线反事实: stash 后全塌) + 全套件回归 exit 0。
- Rule #6: 场景 1 AB `ab-results/2026-10-22-layer-l-sweep-safety/` **PASS** (3 evals × 2 臂; claim_swept 解读=非benign / 邻居 30h=untouched vs swept / 长会话=周期刷 vs 仅入口); 代码面 substitute = 17 SC; rule6_note 见 spec。

## [1.77.0] - 2026-10-21 — issue-groomer-p1-mvp: 新增 issue-groomer skill (`10CG/Aria#238`; MINOR: 新增 Skill = MINOR+, 版本管理约定)

### Added — 新 user-facing skill `issue-groomer` (卫星仓 open issue 组合面批量梳理; Skills 42 → 43, user-facing 35 → 36)

五层结构 (spec `issue-groomer-p1-mvp`, DEC-20261018-001 裁定-1~13):

- **fetch 层** (`scripts/lib/fetch.py`): Forgejo 双端点 — issue-list 真分页 (空页终止 = 严格更安全, 短页非终态钉死); comments 端点实测忽略 `limit`/`page` 恒全量返回 (三组实验 + 主 loop 独立复验, Runtime Amendment #1 修正 spec §1 分页前提), 改为**计数对账 fail-closed** (声明数 ≠ 返回数即报错); `rc=0` 空 stdout ⇒ FetchError 非空页 (B.3 A-2); 每仓隔离 + 限速; 三态 `[]` / `None` 结构可区分。
- **Tier A 规则引擎** (`scripts/lib/tier_a.py`): title 前缀 / label / staleness / 活跃度机械粗分; 项目级 `.aria/labels.yaml` 存在时默认层**被整体覆盖非合并** (裁定①, fail-closed 不静默回落); 逐信号 confidence 枚举, unknown 不猜, conflict 互斥裁决; 时钟 seam 含左不含右档位; SC-9 七项具名自检; 受限 stdlib yaml parser; `taxonomy_hash` 单点 SOT。
- **groom-report schema v1.1** (`scripts/groom_report.schema.json`, JSON Schema draft 2020-12): 标签契约封闭键集 + 禁 remove + idempotent const (裁定-8); provenance 双层 (harness 顶层 / model_id 在 assessment); additive-only; v1.0 → v1.1 演进只加 `drift_truncated` / `drift_total` 可选字段。
- **增量状态与复用引擎** (`scripts/lib/incremental.py`): 三面指纹 (issue 面: labels 顺序不敏感 / comments 三态 error 面权威 / 显式排除五键封闭; 上下文面: changes 全树内容级 hash + archive 结构性排除 + handoff=latest.md 指针行非 mtime; provenance 拼接串); Tier A 复用门 (issue_key + 判据输入快照); Tier B provenance 门 (`context_key` 四分量 canonical, Amendment #4) + 7+2 封闭枚举 stale reason + orphaned; **结构性保证**: 引擎无 assessment 写面, 重写 state 后 assessments 字节不变为结构不可达而非纪律 (裁定④); 原子写 temp + fsync + rename; assessments 落点 `.aria/groom-assessments.json` (AI 产物非 cache)。
- **diff 段引擎** (`scripts/lib/diff_engine.py`): 键级面 + 富化基元 seam 切分; drift 候选池 = reclassify ∪ new ∪ assessed 点名 (复用非重评不进); `top_n` 字典序截断语义钉死 (0/None/负/bool 拒); baseline 短路 + 参数校验前置。
- **十一态分类矩阵** (`scripts/lib/classify.py`): 22+1 态 (分量级变体 ③×4 / ⑨×2 / ⑩×5; 关闭重开走 new 不复活; 排除字段负向镜像; 并发 LWW + assessments 字节不变); 19/19 mutation 精确命中。
- **CLI `groom.py`** (11 flag, 与 SKILL.md 零漂移机械核验): 编排五层零复刻; repos 回落链 (config 显式 → issue_scan repos 键 → scan_submodules → `.gitmodules` 推导); assessment 白名单投影 (类型不符面省略不造语义); schema 自校验单点 SOT; 退出码 0/1/2。
- **Tier B 语义评估 SKILL 适配层** (`skills/issue-groomer/SKILL.md`): 三类语义判断流程 (疑似已修可关单 / 优先级 vs 在制轨道 / owner 决策面抽取); **拿不准 = null 不猜**; 落盘前必读 `state.last_run.context_key` 置顶警示; 键结构按 `ASSESSMENTS_SCHEMA_DOC` 机读锚点引用勿手抄; MD 渲染四段骨架。

产出: `groom-report.json` (schema v1.1) 与 `.aria/groom-assessments.json`。no-op 实测: duplicate label add 彻底 no-op (连 `updated_at` 不动, fresh add 会 bump ⇒ 差集保留 = 写放大最小化)。

测试: issue-groomer 套件 **525 测 + 57 subtest 全绿** (B.3 对抗 review 处置轮后, 双席 19 条 1C/3H/4M/11L 全落, 净 +66 测; 15/15 + 19/19 + 22+1 mutation 反假绿验证)。B.3 关键处置: 仓 error ⇒ exit 1 不写 state (重跑幂等); `scan_submodules` 三态; `resolve_git_roots` strict (上下文门不再 fail-OPEN); `mini_validate` 迁生产层 `lib/schema_validate.py`。

### Changed

- `issue-groomer` description 触发面两轮收窄 (场景 4b 驱动, `8b1e920` / `25be385`): 补只读边界句 (不写回 tracker, owner 审阅裁决 a) + v2 前置「批量 / 组合面 / 全量」限定、负面边界前移 (单条核对 → `issue-triage` / 写操作只读 / 快照 → `state-scanner` / changelog / spec 归档不适用); 4b should-not 误触根因经三轮实证升级为「单技能沙箱结构性无法评估兄弟路由边界」, 升级 owner。
- `plugin.json` description 计数 42 → 43 Skills (35 → 36 user-facing); `marketplace.json` 双 version 字段、`VERSION`、README 名册同步。README 名册顺带补齐两个既有缺行: `issue-triage` 与 `session-closer` (后者 v1.50.0 引入后从未入册; 机械核对 36 user vs 名册 33 user 行)。

Rule #6: 新 Skill = 触发面全开。SC-6① 场景 1 AB: with_skill **26/26 全绿** (description v2 后真跑形态复验, 双轮稳定) / without 21/26 (delta +5 为保守下界, 污染面如实申报), 门判 PASS — 结果 `aria-plugin-benchmarks/ab-results/2026-10-19-issue-groomer-rule6/`; SC-6② 场景 4b 地板守卫三轮实跑 (description v2 @ `25be385`): should-trigger **10/10 + 地板 30/30** (10CG/SilkNode#1270 Portkey 修复兑现) / should-not 误触 9/10, 根因升级 = **单技能沙箱结构性无法评估兄弟路由边界** (SOT 处置(1) 修正 description 已走且实证无效, 处置(2) 不推荐) ⇒ 升级 owner; 负控臂 valid; trigger 套件 owner 审阅裁决 a 入库 (首个入库 trigger 套件, #213 T4 解冻先例) — 结果 `aria-plugin-benchmarks/ab-results/2026-10-19-issue-groomer-trigger/`; SC-6④ 第一行 substitute 成文证据 = 本套件 525 结构化测试; 判据表第三行落地 = `aria-plugin-benchmarks/ab-suite/issue-groomer/tier-b-fixtures/` 7 用例定向 fixture (10CG/Aria#240 勘正后范围)。rule6_note 五字段见各任务 `rule6_note` (SOT §4.1)。
## [1.76.1] - 2026-10-20 — secret-guard 时间预算 fail-closed (`10CG/aria-plugin#216` 收口; PATCH: fail-open → fail-closed, 向下兼容)

### Security — PreToolUse secret-guard (时间预算 fail-closed)

- **问题**: hook 的变量展开第二遍 (W10) 与扩展检查 (W9) 在慢平台 (Windows MINGW64 实测 ~2.6× Linux, `#219`) 上, 对尺寸合规但重的命令仍可能越 Claude Code 的 5s hook 超时 → CC 杀 hook 并 **fail-open** (命令未扫描即放行, `#216`)。
- **修复 (C)**: hook 自设时间上界 `SECRET_GUARD_TIME_BUDGET_S` (默认 3s, 封顶 ≤4s < CC 的 5s; `SECONDS` 检查点, bash 3.2 兼容) 在 W10 第二遍 / i×j 链式 / W9 扩展腿; 逾预算即 **BLOCK + 提示拆小 (fail-closed)**, 永不 fail-open。内建直接判定 (`#154` 核心) 先于计时且不受影响; `# guard:ack` 逃生口不变; `_SGV_*` 尺寸预算不变。
- **行为变更**: 极重的含变量命令在慢平台上可能被 fail-closed (拆小或 `# guard:ack`); 典型命令 (~0.47s) 远在预算内、不受影响。
- **已知限制 (归 `#228`)**: C 覆盖 W10/W9; 巨大无变量 raw 命令的 built-in 首遍 O(copy²) 慢路径无时间检查点 (先于本族的旧慢路径), 仍可能在慢平台 fail-open; W10/W9 成本收敛 (B) 与此缺口归 follow-up `#228`。
- 测试: `secret-guard.test.sh` 825 (无 zsh); SC-T1/T1b/T2a baseline-failing + SC-T2b/T3a-c 核心不受影响 + SC-T4 时钟新鲜度 + SC-T5 预算封顶; W14 时档 20/20; bash 3.2.57 + 5.2。

Refs 10CG/aria-plugin#216, 10CG/aria-plugin#219, 10CG/aria-plugin#228

## [1.76.0] - 2026-10-15 — pre-merge-completeness-gate: pre_merge 前置 checkpoint 完整性门 (`10CG/Aria#199`; MINOR: 新脚本 + 新输入面 + 新 stdout 契约, 行为变更见迁移十三条)

### Added — audit-engine `completeness_gate.py` (pre_merge 专属前置完整性门)

- 新脚本 `skills/audit-engine/scripts/completeness_gate.py` (stdlib-only): 在调用任何审计 Agent 之前, 对本次 PR 的作用域逐 (checkpoint, change_id) 做三态判定 (present / missing / not_applicable), 全部非 missing 才放行 (exit 0); 一对 missing 即整体 fail (exit 1)。
- 五个输入参数: `--repo-path` (锚点仓根) / `--diff-repo-path` (diff 仓根; 同仓形态显式传与 `--repo-path` 相同的值) / `--base` (diff 仓主干远程跟踪 ref, 无缺省) / `--anchor-base` (锚点仓主干远程跟踪 ref, 缺省 = `--base`) / `--change-id` (显式作用域, 可重复; 与 `--no-spec` 互斥)。
- 16 键 stdout JSON 契约 (含 `elapsed_ms` 墙钟毫秒, `int`); 报告归属按文件名以 `-<change_id>` 结尾的末段界定, 他 change 的报告与子目录内的报告不计入; `[OK]` / `[INFO]` / ERROR 三种人读行。

### Changed — 完整性检查 Step 3-5 改为按 change 匹配与三态

- `audit-engine` 的完整性检查 (execution-modes.md 与 SKILL.md 的 Step 3-5) 从「glob 文件名 + 目录里有报告即过」改为「经 completeness_gate.py 按 (checkpoint, change_id) 三态判定」; Phase A-only (diff 全落 `openspec/changes/<change>/` 与 `.aria/audit-reports/` 下) 的 post_implementation 判 not_applicable 并以 `[INFO]` surface。
- `phase-c-integrator/SKILL.md` 步骤 5 接线: 门 pass 而精确 off 的跳过分支保留; 同文件另两处同形位置与 `audit-engine/SKILL.md` 的 pre_merge 启用判读一并改为按 C.2 pre_hook 步骤 3 的优先级链 (config 显式值 > `adaptive_rules` 推导值)。

### 迁移 (行为变更十三条 — 全部仅影响 `audit.enabled=true ∧ checkpoints.pre_merge != off` 的采用方; 本仓不在其中)

1. 曾经的假绿 (他 change 的报告、子目录内报告被误计入) 会变成 `missing` 阻断 —— 这是修复本身。
2. `allow_incomplete_checkpoints` 的豁免面收窄: 仍逐对评估三态并全部留痕, 只把 missing / scope_unresolved / spec_level_undetermined / no_spec_unverifiable 降为 `bypassed` (exit 0) 并短路终止求值; `no_spec_contradicted` / `change_id_unanchored` 不被本键豁免。
3. 空纳入集分格处置: 官方 config-example 场景 A (manual + 仅 pre_merge 显式开) 与 legacy `agent_team_audit_points: ["pre_merge"]` 仍 pass, 仅新增一行 `[INFO] 无前置 checkpoint 纳入校验` 留痕 (零行为变化); adaptive 档 Level 1 change 落同判的格 D (`[INFO] 文案不同`); `audit.enabled != true` 或 `pre_merge == off` 时脚本被直调, 从静默 pass 变为 exit 2 (`audit_not_enabled` / `pre_merge_not_enabled` —— 生产路径有调用方守卫, 不可达)。
4. `allow_dangling_change_ids` 继承到 S1 锚点校验 (新增): 开该键的迁移期采用方, 锚点缺失只记 `[WARN]` 并按零报告继续评估, 不 exit 2。
5. 坏 config JSON: `config_unreadable` exit 2 (fail-closed), 刻意不同于 config-loader 散文的「警告 + 返回默认值」—— 否则损坏的 config 会静默落成空纳入集。
6. adaptive 档 Level 解析失败 (proposal 无可解析 Level 行): `spec_level_undetermined` exit 2; 逃生口 = `allow_incomplete_checkpoints` (降 bypassed) 或 `allow_dangling_change_ids` (降 `[WARN]` 并跳过 adaptive 推导)。
7. `adaptive_rules` 推导的 checkpoint 首次真的进入校验面 (改前散文按字面键逐 key): 场景 B/C 采用方会新看到 `missing` —— 这是修复本身 (该跑没跑原查不出); 生产路径可达性由调用方步骤 3 同步改读优先级链保证。
8. `audit.mode` 取值不在四值枚举内: 从静默 off (空纳入集盖章 pass) 变为 exit 2 (fail-closed)。
9. 门首次引入 git 依赖: `--base` / `--anchor-base` 解析失败或 merge-base 失败一律 `git_failed` exit 2 —— 浅克隆 / 无远程跟踪 ref / 容器内无 git 的环境从「静默通过」变硬阻。
10. 跨仓 + Level 1 (`--no-spec`) 且锚点面零 diff: `no_spec_unverifiable` —— 可由 `allow_incomplete_checkpoints` 豁免降 `bypassed` (exit 0); `allow_dangling_change_ids` 不覆盖。
11. adaptive 档新纳入 checkpoint 的报告在产出侧调用链上不产出 ⇒ 这批采用方会拿到新的假红: ERROR 模板的 Fix 清单已补可执行条 (在 `audit.checkpoints` 里**显式写**该 checkpoint); 产出侧四个调用点的接线改造另有跟踪 issue (号在 Phase D 开出后记周期 handoff)。
12. audit-engine 入口第二道启用守卫改读优先级链 + adaptive 档取上界: 场景 B/C 采用方的 pre_merge 从「门从不跑」变成「会跑」。
13. `post_brainstorm` 不再作为前置依赖 (checkpoint 排除五项之一, 与 mid_post_spec 等同列)。

Rule #6: 两个套件照跑 (`ab-suite/audit-engine.json` delta.pass_rate +0.27, 定向 eval 3 without 臂 1/5 < with 臂 5/5; `phase-c-integrator` 套件逐 eval 零回归), 结果 `aria-plugin-benchmarks/ab-results/2026-10-15-pre-merge-completeness-gate-rule6/` (10CG/Aria 主仓)。

## [1.75.0] - 2026-10-15 — secret-net-l3-and-bypass-paths: 检测网补洞 + 旁路收口 (`10CG/aria-plugin#154` / `10CG/aria-plugin#203` / `10CG/Aria#221`; MINOR: 新检测能力 + 新输入面 + 新拦截族, 向下兼容)

### Security — PostToolUse secret-scan (检测 + 告警, 不改写输出)

**背景**: 2026-08-20 事故的 JSON `token` 键与 2026-09-26 事故的 `JWT_SECRET = <值>` (等号两侧带空格) 都从全部既有模式底下穿过; 更深的前置缺口是提取链只认 `output` / `content` / `stdout`, 而 Claude Code 2.1.285 的 Read 结果是 `{type:"text", file:{content,…}}` —— **生产中 Read 从未被扫描** (旧 Read 用例用合成形状, 所以一直绿)。

**修复**:
- 提取链补 `.tool_response.file.content` (Read) 与 `.error` (失败调用); NUL 分隔的内容 (`/proc/<pid>/environ`、`env -0`) 另加第二个视图 (含 NUL 的输入在两个视图上各扫一遍, 同一凭据的计数可能多一份, 只会多不会少)。
- `hooks/hooks.json` 为 secret-scan 增一条 `PostToolUseFailure` 注册 (matcher、命令、超时同其 `PostToolUse` 条目; 其余注册零改动): 失败的工具调用 (Bash 非零退出等) 不触发 `PostToolUse`, 它们的错误文本此前整体失明。输出里的 `hookEventName` 取输入的 `hook_event_name`, 因为 harness 按实际触发的事件校验它。
- 6 个通用键形 tag: `json-credential-field` / `json-env-secret-key` / `kv-secret-assign` (INI / env / YAML 赋值, 含等号两侧空格、引号、`export`) / `auth-header-token` / `cf-access-client-secret` / `cli-secret-flag`。值先过分类器: placeholder 白名单 (FAKE / PLACEHOLDER / NOT-REAL / `[REDACTED…]` 整值、`<…>`、`${…}`、`{{…}}`、掩码、以 `…` 结尾的截断值)、熵下限 (小写 / 大写 / 数字至少两类)、路径形、点分标识符链 (如 `process.env.X`)。
- 告警文案 (`additionalContext`) 多一段事实陈述: 命中的 tag 与来源工具 (`tags: …; source: …`); 不含 `tool_input` 的任何文本。
- 日志 `secret-scan.log` 每行多一个 `fp=` 字段: 每个计入的 span 一个指纹 (值 ≥16 字符取 sha256 前 8 位, 更短只记长度; 至多 10 个), 不含值。
- 两个测试套件把 `HOME` 指向自建临时目录 (不再往真实 `~/.claude/logs` 追加夹具事件), 既有夹具改为运行时拼装。

### Security — PreToolUse secret-guard (按命令文本拦截)

- **`app.ini`**: Forgejo / Gitea 服务端配置 (`JWT_SECRET` / `SECRET_KEY` / `INTERNAL_TOKEN` 与数据库口令都在其中) 进 Bash 面 (29 个打印型读取器 + `python3 -c` / `node -e`) 与 Read/Edit 面, tight credit。
- **进程表**: 带完整命令行列的 `ps` (`ps aux` / `ps -ef` / `ps -eo pid,args` 等)、`pgrep -a`、`pstree -a`、`top -c`、`docker top`、`docker ps --no-trunc`、`/proc/<pid>/cmdline|environ` (pid 位置放宽到 `self` / `$$` / glob / 变量)、11 个远程与外壳包裹下的 `env` / `printenv` 转储。
- **项目扩展入口 `.aria/secret-guard.paths`** (新输入): 一行一个字面子串, 大小写不敏感, **只增不减** (内建先判; 复用内建的同一判定函数, 不另写状态机); 限额 32 KiB / 200 条 / 每条命令前 64 处出现; 失效即**整体忽略且静默**; 保护边界与「条目选最短特征子串」的建议见 `README.md` / `README.zh.md` 与 standards `secret-hygiene.md` §5.6。
- **变量间接 (`partial` 修复)**: 字面赋值 (`f=…; cat "$f"`、`for f in …`、单层链式) 在内建判定全部放行之后再判一遍替换后的副本; 数组、`read <<<`、引号夹在路径中间、`cd` 后相对名、glob、`set --`、`$(printf …)`、跨两次工具调用的变量不覆盖, 由 secret-scan 在输出侧兜底。
- **两处误拦修复 (新放行)**: `python3 -c` / `node -e` / `lua -e` 里 `os.environ` / `os.environb` 的**单键读取** (`.get(` / `[ ]`, 与基线放行的 `os.getenv(` 同一信息量); jq 的 `keys_unsorted` 与 `map_values(length)` (锚定写法)。整表导出与遍历、`.env` 家族经解释器读取**仍拦**。
- **拒绝文案零改动** (BLOCKED 文本归一化后与基线逐字节一致): 「凭据不要放命令行参数」的建议落 standards `secret-hygiene.md` §3.8, 不进共用文案。已知不一致: 共用文案的 `Acceptable filters` 对 tight 族无效 (已记入 SOT §2.5 注与 hook 头注释)。

### 行为变更双向申报

- **新拦截**: `app.ini` 族 (含 `app.ini.bak` 一类备份与模板文件名); 项目扩展条目; 变量间接展开后命中的读取; 进程表族 —— 含以往放行的日常检查习惯 `ps aux | grep …` (及 `ps -aux`)、取 PID 的 `ps aux | grep X | awk '{print $2}'` (替代: `pgrep -f …`)、`ps axo pid,comm`、`ps aux | grep -c X`; 包裹下带变量名的 `printenv <NAME>` (以往放行的容器内单变量核对由放变拦, 改走 `# guard:ack`)。文本提及的误拦 (含 `ssh` / `watch` 这类包裹词再出现进程表形态的提交信息、`echo`) 见 SOT §2.5。**新拦截在 Layer 2 (aria-runner 容器, 无人值守) 里同样生效**: BLOCKED 文案里的 `# guard:ack: <理由>` 在那里由执行方 AI 自己写、没有人复议, 本次不改这一既有机制。
- **新告警**: Read 结果首次被扫描 (读含逼真示例值的文件会告警); 失败调用的错误文本 (`PostToolUseFailure`) 首次被扫描 (该事件上 `additionalContext` 的端到端送达待 post-ship 验证); NUL 分隔内容首次可被检出; 6 个新 tag (含已知误报类, 如文档里以 ASCII `...` 截短的示例值)。
- **新放行**: `os.environ` 单键读取; jq `keys_unsorted` / `map_values(length)`。
- **新静默**: 既有 `json-secret-field` 上的整值占位 / 掩码 / wrapper 占位 / 以 `…` 结尾的截断值; 哨兵回灌造成的重复计数。
- **日志**: `fp=` 字段 (仓内无读取方)。
- **性能 (CPU)**: Read 面每次多一次扫描 (整进程 CPU 时间约 0.104 s → 约 0.299 s; 60 KB 无命中文本约 0.345 s); Bash 面无扩展文件时约 +24% CPU、Read 面约 +7%; 含 `$VAR` 引用的命令因变量间接的第二遍约为基线的 1.45–2.5 倍 (内建先判, 已被拦下的命令不付第二遍); 200 条扩展条目约 +30 ms / 次调用; 命令里出现列入的路径时多付一遍内建判定 (约 2 倍, 与出现点数无关); 长单行 L3 输入的匹配与取值对长度线性。以上为 Spec 原型量级; TASK-010 实测 (268da8f→目标, 交错 CPU min/5): f 1.55–1.72× · g 1.04–1.13× · fh 1.99× · i 1.15–1.23× · i3 固有 1.14–1.74× / 300KB 不带引号 kv 3.04–3.41×; W14 全部 20 个有界档 PASS。

### Documentation

- standards `conventions/secret-hygiene.md` 1.1.2 → 1.2.0 (additive): §2.2 `app.ini` 行 / §2.5 进程表行与 tight 族注 / 新增 §3.8「长时进程的凭据传递」(命令行参数不得含凭据, 与短命令以 60 秒分界; §3.1–§3.7 与 §4 的短命令示例逐字节不变) / §5.1 勘正 (secret-guard 是 Bash + Read/Edit blocker) / §5.2 追加 `updatedToolOutput` 事实 / 新增 §5.6 项目扩展入口; 三处 secret-guard 自测计数与一处 secret-scan 计数同步。
- `README.md` / `README.zh.md` 的 Hooks 用法小节: `.aria/secret-guard.paths` 用法 (字面子串、最短特征子串、保护边界)、`PostToolUseFailure`、`updatedToolOutput` 事实各一句。
- 两个 hook 的头注释勘正 (只改注释, 去掉整行注释后与改前逐字节相同): 去掉陈旧的 `~100` / `49` / `~15` 数量字面与不存在的 argon2 声明; 改写与 `updatedToolOutput` 实测矛盾的「无字段可替换」一句; 补 Read 的 `file.content` 形状与失败事件的 `error` 契约; 记本 change-id。`VERSION` 里 v1.24.0 条目的「output REDACT」改为 detect + warn。

### Tests

- `secret-guard.test.sh` 599 (593 无 zsh) → **822 (816 无 zsh)**, 含 census `family_count` 61 → 64 与新族探针、未绑定变量注入自测、测试内 SC-8 五档延迟闸 (阈值与口径不改); `risky_patterns` 静态行数 149 (预算 ≤ 150)。`secret-scan.test.sh` 49 → **129**, 头注释 `Coverage: K cases` 与一条读取它的自检断言 (K 与实跑总数一致)。standards `secret-hygiene.md` 的计数与二者同步。
- 验收探针 `baseline_probe.py` (WPA_BASH32 + WPA_REQUIRE_ALL=1) 目标态全部 `yes`, PROBE_EXIT=0 target shape holds (baseline-failing 226 · doc-sync 26 · reverse-guard 82 · allow-guard 70 · known-limit 40 · zero-regression 9; 30a = 另跑的 git-history 腿); SC-30 真 checkout guard 816/816 · scan 129/129; W14 时档 20/20 有界档 PASS。

### Notes

- **未做 (范围外)**: L3 升级为「检测 + 脱敏」(`updatedToolOutput`, 产品级, 端到端未验证); Grep 工具读敏感路径 (两层 matcher 都不含 Grep, 结构上无法在本次修); 凭据轮换 (决策单另行处理); WP-B (`10CG/Aria#223` + `10CG/aria-plugin#207`)。
- **覆盖关系**: `10CG/aria-plugin#154` 全覆盖; `10CG/aria-plugin#203` 部分覆盖 (服务端配置 + 扩展入口; 变量间接为 `partial` 修复, 输出侧由 secret-scan 兜底); `10CG/Aria#221` 部分覆盖 (进程表列举与两处误拦已做; 「拒绝文案加一句」改落 SOT)。
- **post-ship 复验** (发版后, owner 更新插件缓存并重启会话后执行): 惰性诱饵验证 Read 提取、进程表与 `app.ini` 拦截、NUL 前提、失败事件送达。

rule6_note: hook bash 代码 + 测试 + 头注释 / 计数 / SOT 文档与 README, 零 SKILL.md、零 `description`、零 `references/` 变更 → 不属 Skill 变更 (`decision_table_row: n/a`, `description_changed: no`), 验证口径为 substitute: 各 SC 的 baseline-failing 行 (基线实跑全红) + 两个套件回归 + 对 canonical hook 的直调探针 + 发版后经 harness hook 链的 post-ship 复验。唯一改动 AI 可见文本的 hunk 是 secret-scan 告警 `additionalContext` 里插入的「tags + source」事实陈述 (判据表第 1 行, 描述性: 不含指示行为的措辞, 不含 `tool_input` 文本; 可证伪锚点 = 插入段之外的全串与基线逐字节相等); L1 的 BLOCKED 文案零改动。该分类为 AI 依 `skill-benchmark-exemption.md` 自行判定, 已列入 Spec「待 owner 复议」。

## [1.74.1] - 2026-09-30 — issue_scan 翻页取全并显式标注截断 (`10CG/aria-plugin#182`; PATCH: 缺陷修复, 新增字段均为 additive)

### Fixed
- **state-scanner `collectors/issue_scan.py` — open issue 超过 `limit` 的仓被静默截断**: 每个仓只发一次 `limit=20` 的请求, 并把 `len(items)` 当 `open_count`; Forgejo 按新→老返回, 丢掉的恒是最老的单。实测 scanner 报 48, 同一时刻 API 分页全量 130 (`10CG/Aria` 20/46, `10CG/aria-plugin` 20/76), 被藏的含泄露类 issue。现在 Forgejo 翻页直到服务端返回**空页**; GitHub 一次 `gh issue list --limit 1001` (上限 1000 + 1 行探针)。
- **旧缓存不再被当完整数据服务**: `issue_status.schema_version` 1.1 → 1.2, reader 只接受 1.2 —— 1.0 / 1.1 缓存至多 `limit` 条且无法判断是否被截断, 升级后一次性重新拉取 (否则 15 分钟 TTL 内继续服务截断结果)。

### Added
- `issue_status.truncated` (顶层) 与 `issue_status.repos[*].truncated` / `truncated_reason` (**恒存在**, 含失败条目): 列举是否提前结束。`truncated_reason` 封闭集: `max_items` (触及单 repo 1000 条安全上限, 按整页取整) / `pagination_stalled` (服务端整页返回已见过的条目, 即无视 `page`)。触顶时 `open_count` 只是下界。
- 测试: `tests/test_issue_scan_pagination.py` (新建, 23 条; 未改生产代码时 22 红 1 绿) + `tests/_helpers.py` 共享谓词 `past_last_issues_page` (三个只 mock 首页的测试替身共用)。

### Changed
- **`limit` 由事实上的总量上限改为每页条数** (Forgejo 夹到 1..50; GitHub 不使用该值)。既有的 `limit: 20` 配置继续有效, 结果从「最新 20 条」变为「全部」。
- 首页请求 URL 与修复前逐字节相同 (无 `page=`), 第 2 页起追加 `&page=N`; 终点判据是**空页**而非「短页」(服务端页大小可被夹小, 短页不等于最后一页); 重叠页按 issue 号去重。
- 首页之后某一页失败 → 整个 repo 记 `fetch_error`, 不返回残缺列表 (与修复前单次请求失败的粒度一致)。
- **触碰的文档面**: `references/state-snapshot-schema.md` (issue_status 字段 + 「Pagination and truncation」小节) / `references/issue-scanning.md` (v1.2 小节 / 缓存兼容表 / `limit` 配置行 / prose 手工路径只取首页的说明) / `config-loader/SKILL.md` (`limit` 语义两行 YAML 注释)。
- **已知边界**:
  1. 触顶上限按整页取整 (`1000 // 页大小`), 页大小不能整除 1000 时实际保留略少于 1000 条; 标注本身仍准确 (探针页保证)。
  2. GitHub 大仓 (数百条 issue) 的 `gh` 单次调用受 `api_timeout_seconds` 约束, 可能由「静默截断」变为 `timeout` (显式失败)。
  3. 手工 prose 路径 (`mechanical_mode=false`, 计划移除) 仍只取首页, 不写 `truncated`; 以 `scan.py` 为准。
  4. 没有加 `10CG/aria-plugin#182` 建议的 `total_available` (默认取全后恒等于 `open_count`, 冗余) 与「取样规则可配置」(已无 cap, 无对象)。

### Notes
- **同形缺陷未在本版处理**: `issue-triage` 的 `collectors/_inflight.py` (开放 PR 列表) 与 `collectors/_issue.py` (评论列表) 同为单次 `limit=50` 请求, 超过 50 条会静默丢数据 —— 跟踪见 `10CG/aria-plugin#208`。
- **Rule #6**: 判据表第 1 行 (描述性 + 纯 collector 代码, 先例 v1.60.0) ⇒ substitute: 结构化 baseline-failing 测试 (新增 23 条, 基线 22 红) + 10 种坏实现变异全被抓 + 真实 Forgejo 两态负控 (完整态 130 = API 全量; 触顶态标注出现 / 消失), **未跑 AB** (`description_changed: no`; 套件对 collector 输出零覆盖, 见 `10CG/aria-plugin#205`)。唯一碰到 SKILL.md 的一处是 `config-loader/SKILL.md` 两行注释, 按「事实性同步」归类。该归类为 AI 依 `skill-benchmark-exemption.md` §2 自行判定, 已交接请 owner 复议。
- 全插件 `skills/run_all_tests.sh`: 11 OK / 0 FAIL / 0 SKIP, 共 2205 个测试。

## [1.74.0] - 2026-09-28 — handoff-multibranch-subdir-path-fidelity (`10CG/Aria#195`; owner 2026-09-12 裁 MINOR: 三个恒存在机读字段 + 采用方可见的行为变化, 同 v1.70.0 D5 先例)

### Fixed
- **state-scanner `collectors/handoff_multibranch.py` — 放在子目录里的交接文件读不到**: 枚举用 `git ls-tree -r` 递归, 却只把 basename 交给下游, 下游再用写死的 `docs/handoff/<basename>` 拼回路径 ⇒ 任何放在 `docs/handoff/archive/` 这类子目录里的 `.md` 都拼出一个不存在的路径, `git show` 失败, 每个文件一条 `handoff_multibranch_git_show_failed`, `scan.py` 恒 exit 10。现在枚举交出相对 `docs/handoff/` 的路径, 全部四个拼路径点 (collector 内读内容 / 取提交日 / legacy track_id 三处, 加 `scan.py` 里 AC-5 ancestry 检查 `_same_branch_head_unreachable_tracks` 一处) 都从它拼, 前缀一律从常量 `_HANDOFF_TREE_PATH` 派生。连带修掉两件: 同名不同目录的两份文件不再串读成同一份内容; 子目录里无 frontmatter 的老交接不再因路径拼错拿到空 `updated_at`。
- **非 ASCII 文件名 (条件式)**: 枚举改用 `git ls-tree -z`, 使 `docs/handoff/` 的枚举**不再依赖** `core.quotePath` —— 该配置为默认值 (true) 时, 非 ASCII 文件名此前被转义并加引号, 在 `.md` 过滤处被静默丢弃 (看板上没有这份文件, 也不报任何错); 设为 `false` 的采用方此前不受影响。
- **读不到的文件不再伪造 legacy track**: `git show` 失败时, 旧代码追加一条 `status: legacy` / `owner_container: unknown` 的假 track —— 上游看着像真数据, 下游每个 collidable 过滤都把它丢掉, 整类交接隐形而快照照常。现在只报 `handoff_multibranch_git_show_failed` 并计入新字段 `unreadable_count`, 不产出 `tracks[]` 行。

### Added
- `tracks_multibranch.tracks[].rel_path` (**恒存在**, 真 track 与 legacy 行都有): 相对 `docs/handoff/` 的路径, 顶层文件等于 `filename`, 子目录文件形如 `archive/x.md`。所有 git 对象路径都从它拼; `filename` 保持 basename, 永不带目录段。
- `tracks_multibranch.unreadable_count` (**恒存在, 默认 0**, 分支枚举失败的早退形状里也有): 枚举到但内容读不到 (`git show` 失败) 的文件数。前缀守卫跳过的行、名字不是合法 UTF-8 的路径**都不计入**。
- `write_latest_md` 返回键 `degraded_reason` (**三支恒存在**): `None` (写出了真指针) / `"missing_filename"` / `"target_in_subdir"`; `skipped` 与 `banner` 两支恒为 `None`。取值由 renderer 回传, 页面文字与机读字段出自同一次判定。
- 两个新 soft_error kind, 与既有四个一样双通道发布 (`CollectorResult.errors` 与 `tracks_multibranch.errors[]`): `handoff_multibranch_unexpected_path_prefix` (枚举到不在 `docs/handoff/` 之下的路径: 只跳过该行, 不上升为整支分支的错误) / `handoff_multibranch_undecodable_path` (名字不是合法 UTF-8: 显式跳过)。
- 测试: `tests/test_handoff_multibranch_path_fidelity.py` (新建, 22 条) + 夹具 `tests/fixtures/handoff-multibranch-flat-baseline-2026-09-25.json` (平铺仓基线, 钉「平铺仓取值逐字节不变」)。

### Changed
- **`legacy_count` 语义收窄**: 只计「读到了、但 frontmatter 缺失或不完整」的文件; 读不到的文件改计 `unreadable_count`, 不再混进 legacy。
- **子目录采用方的 `collision.kind` 可能由 `none` 翻到 `cross_owner`**: 子目录里带真 `owner-container` 的交接此前被伪造成 `owner_container: unknown` 的 legacy 行 (被 collidable 过滤排除), 修复后成为真 track 进入碰撞判定。这是修复的预期结果, 但读 `collision.kind != none` 的面 (`SKILL.md` coordination 闸门、`references/rules/advanced-rules.md` 规则 1.54) 可能**突然开始**出现并发碰撞告警。同理 `collision.identity_advisories[]` 可能多出条目 (legacy 行此前本就被跳过, 故只有加法、没有减法)。
- **顶层 `errors[]` 可新增 `snapshot_self_contradiction` / `snapshot_consistency_inconclusive`**: AC-5 ancestry 检查此前对子目录 track 拼错路径、拿到空 SHA 后静默跳过; 修好后首次真的走到 `git merge-base --is-ancestor`, 这两个 kind 就是这项真检查的产物 (各带 `tracks` 子键)。track 缺 `rel_path` 时直接跳过, 不再拿 basename 猜路径。
- **dedupe 排序键加第 5 级** `(rel_path == filename, rel_path)`: 同一 basename 可合法出现在不同深度之后, 前四级 `(parse_ok, updated_at, filename, branch)` 会完全并列, 胜者退回迭代顺序; 现在顶层行优先, 子目录行之间取字典序最大的 `rel_path`, 结果与 `tracks[]` 的构建顺序无关。legacy track_id 公式随之由 `legacy:<branch>:<filename>` 改为 `legacy:<branch>:<rel_path>` (平铺仓两者相同)。
- **`latest_md_writer` 单 active track 且目标在子目录时写降级页, 不写真指针**: 相对指针无法指向子目录 (读回指针的 `collectors/handoff.py` 只扫顶层、不递归, 链过去也读不到), 改写一页注明原因的降级页; `action` 仍为 `"pointer"`, `degraded_reason = "target_in_subdir"`。
- **触碰的文档面**: `references/state-snapshot-schema.md` §`tracks_multibranch` (新字段 / 读不到不产出行 / 非 ASCII / 五级排序键 / 两个新 kind; `latest.md` 排除句勘正为任意深度 (现状, 非新行为); `updated_at` 注释勘正为 author date `%aI`; fail-soft 早退形状补 `unreadable_count` 并勘正 `collision` 为三键) · collector 模块与各函数 docstring · `_HANDOFF_TREE_PATH` 常量注释 (旧注释「trailing slash required」与取值不符, 已勘正) · `latest_md_writer` 返回契约与页面文字 · `references/phase-1-collectors.md` (writer 返回 dict) · `references/layer-l-integration.md` (单 track 行补子目录限定) · standards `conventions/session-handoff.md` §2.3 latest.md 派生行为 (**Amended**: 新增「目标不在顶层」第三态, 仅适用于经机械 `latest_md_writer` 写入的路径; 该文件 Version 同批升 1.4.0)。
- **已知边界**:
  1. 非 ASCII 修复只覆盖**可解码 UTF-8** 的名字, 且准确含义是「枚举不再依赖 `core.quotePath`」, 不是无条件修掉一个漏扫 bug。
  2. 名字不是合法 UTF-8 的路径 (解码后带 U+FFFD) 显式跳过并报 `handoff_multibranch_undecodable_path`, **不**计入 `unreadable_count`。
  3. `tests/fixtures/reference-snapshot-aria.json` 本轮未重采样 (其 `tracks_multibranch` 仍无 `rel_path` / `unreadable_count`)。
  4. `n_active` 可由 1 翻到 ≥2: 子目录归档件转成真 active track 后被 `_get_active_tracks` 收进, `write_latest_md` 可从 pointer 支翻到 banner 支, 而 banner 不含 `**Latest**: [` 行 ⇒ 姊妹 collector 的 `latest_source` 静默退回 `"mtime"` 且零 soft_error。该分支行为在任何多 active track 的仓里早已如此, 本版只扩大了可达人群。
  5. 被 `git mv` 进子目录的无 frontmatter 老交接, `updated_at` 仍取 mv 那次提交的日期 (`git log -1` 取最近一次触碰该路径的提交, 加 `--follow` 也一样) —— 这是「无 frontmatter 时拿提交日当会话日」这一 fallback 的固有语义, 本版不处理, 也不加 `--follow`。

### Notes
- **读侧遗留缺口不在本版**: `collectors/handoff.py` 仍按扁平布局读 `latest.md` 指针 (子目录下的指针读不回, 也认不出「没有真指针」), `phase-d-closer/references/handoff-mechanics.md` 的 AI 手改路径也未同步第三态 —— 跟踪见 `10CG/aria-plugin#204`。
- **平铺仓 (含 Aria 自身) 零行为变化**: `filename` / `track_id` / `legacy_count` 取值逐字节不变, 冻结语料未重生成; `snapshot_schema_version` 保持 `"1.0"` (纯 additive)。
- **Rule #6**: 照跑 state-scanner AB (判据表第四行「拿不准 ⇒ 照跑」)。13 个 eval 两臂同为 50/78, `delta.pass_rate = +0.0000`, 与跑前预测相符; 结论「未被有效测试」(套件对 collector 输出零覆盖, 本仓也没有子目录输入), owner 2026-09-27 裁放行。鉴别力由 substitute 证据承担 (RED 记录 + 三步法反事实 + 全量回归 + 活体 dogfood); 套件缺口开 `10CG/aria-plugin#205`。结果在主仓 `aria-plugin-benchmarks/ab-results/2026-09-27-handoff-multibranch-rule6/`。
- **测试**: state-scanner `run_tests.py` **1627** 全绿 (1605 → +22); pytest 腿 `test_collision.py` 28 条 + phase-d-closer 11 条全绿。

## [1.73.3] - 2026-09-13

### Fixed

- **`check_bare_issue_refs.py` 报错只打印违规行, 不告诉人该怎么写** (`10CG/aria-plugin#196` 第一件) — owner 2026-09-13 裁定修法 B
  (写法约定进 `standards/conventions/content-integrity.md` §4.4「Issue / PR 引用写法」, 检查器豁免集不放宽); 完整做法的第二半是
  检查器把读者指到那一节。现在有违规时在计数行后打印 `CONVENTION_HINT`: 规范路径 + 规则 1 (跨仓一律 `<org>/<repo>#<n>`) +
  规则 2 (`#` 只留给 issue / PR, 文内编号直接写数字) + 三类豁免; 零违规不打印 (提示不是横幅)。
- **仓名带 `.` 的全限定引用被判成裸引用** (`10CG/aria-plugin#196` 第二件) — 旧版 `QUALIFIED` 的 repo 段一律禁 `.` (为了拒
  `a/b.md#1` 单级路径伪装), 结果真仓 `10CG/10cg.local#40` 也被拒; 2026-09-13 写 `10CG/10cg.local#40` / `10CG/Aether#404` 草稿时各误报一次。
  修法: repo 段允许 `.`, 但以**封闭扩展名集** `FILE_EXTENSIONS` (md / py / yaml / json / sh 等) 结尾的仍按路径伪装拒
  (`_is_path_disguise`); 两级路径 (两个 `/`) 的排除不变。最新 handoff 实扫 33 → 19, 少掉的 14 条全是 `10cg.local` 引用。
  封闭集是 fail-CLOSED 精神下的唯一扩展点: 采用方撞到新扩展名往里加, 不做开放式启发。

### Changed (注释, 无行为变化)

- 同版收入 `v1.73.2` 之后两个未发版的纯注释合并 `308ccce` / `fcbc8ac`: `multi_remote.py` / `runtime_probe.py` / `spec_complete.py` /
  `phase1_gate.py` 四处代码注释里的步骤编号由带圈数字改用普通数字 (对齐 content-integrity §4.5)。

### Verification

- `tests/test_check_bare_issue_refs.py` 新增 6 条: 旧代码 **3 红** (带 `.` 仓名放行 / 放行区间只覆盖自己 / 违规输出含规范指引)
  + 3 护栏绿 (单级路径伪装含 `10cg.local.md` 变体仍拒 / 两级路径仍拒 / 零违规无指引), 修后 22/22 绿
- 规范文件 `content-integrity.md` 自扫仍 rc 0; 全量 harness `skills/run_all_tests.sh`: 7 OK / 0 FAIL / 4 SKIP (未装 pytest), 2003 → 2009; state-scanner 1599 → 1605

### Notes

- Rule #6: 改动为 deterministic 手动自检脚本 + 其测试, 不在任何 SKILL.md 指令面, description 未动 ⇒ substitute (改前必红的结构化测试)。
- 该脚本仍是手动自检工具, **不是**已启用闸门 (owner 2026-09-13 裁定暂不注册进 `.aria/state-checks.yaml`); Spec 不得把「整份文件 rc 0」写成验收门槛。

## [1.73.2] - 2026-09-13

### Fixed

- **state-scanner 扫描后本地协调 ref 不更新, 却报「已刷新」** (`aria-plugin#197`) — Phase 0.5 `remote_refresh` 的 Fetch 2 原为
  `git fetch origin --no-tags refs/aria/coordination` (只有源, 没有目标): git 只写 `FETCH_HEAD`, 本地 `refs/aria/coordination` 不动,
  leg 却报 `coordination_ref_present=True` ⇒ `layer-l-integration.md` 的新鲜度谓词 (`success AND coordination_ref_present`) 在落后的本地视图上照样通过。
  2026-09-12 实测本地落后 origin 7 个提交 / 3 天; `--heartbeat-only` 不自带 fetch, 会在这份旧基底上刷新 claim。
  修法: refspec 改为 `refs/aria/coordination:refs/aria/coordination`, **不加 `+`** —— 本地缺失或远端领先时创建 / 快进;
  本地领先或分叉 (有未推送的 claim) 时 git 拒绝更新、本地不被覆盖, 走既有非良性分支 (`coordination_ref_present=null` +
  soft_error `coordination_ref_fetch_failed`, 标签 `non_ff`), 即「未核实」; 远端缺失仍按良性处理。

### Changed (语义, 非形状)

- `coordination_ref_present == true` 现在意味着本地 ref 已与 origin 对齐 (此前只意味着 fetch 命令成功); `snapshot_schema_version` 不变。
  本地领先 / 分叉的仓库会看到新的 `coordination_ref_fetch_failed` soft_error (scan exit 10), 直到本地未推送的协调提交被推出或并集合并。

### Verification

- 新测试 `tests/test_remote_refresh_coordination_local_ref.py`: 真 git + 本地裸仓 6 例 —— 旧代码 **4 红** (远端领先 / 本地缺失 / 本地领先 / 分叉)
  + 2 护栏绿 (已相等 / 远端缺失), 新代码 6 绿
- 真实仓库 dogfood: 本地协调 ref 退回一格后扫描, 自动快进回 origin, `present=True`, 无软错误
- 全量 harness `skills/run_all_tests.sh`: 7 OK / 0 FAIL / 4 SKIP (未装 pytest), 2003 测试; state-scanner 1593 → 1599

### Notes

- Rule #6: 改动为 scan.py collector 代码 + 描述性文档, 无 SKILL.md / description 变动 ⇒ substitute (改前必红的结构化测试)
- 同期普查的 `aria-plugin#198` (Status 括号内旧状态参与归类) 未随本版修复: 方案影响 31 条状态归类 (30 条在归档区), 数据见该 issue comment 23605

## [1.73.1] - 2026-09-12

### Fixed

- **state-scanner 测试时钟半冻结** (`aria-plugin#194`) — `tests/test_handoff_multibranch_collision_dedupe.py` 只给 renderer
  (`render_track_board(..., now=_FIXED_NOW)`, 6/6) 冻结了时钟, 没给 collector (`collect_handoff_multibranch(root)`, **0/16**) 冻。
  该文件夹具全为硬编码绝对日期, 撞上 `lib/constants.py::LAYER_H_ACTIVE_WINDOW_DAYS = 30` 的活跃窗口 ⇒ 承重夹具行按日历逐条掉出窗口,
  `collision.kind` 落 `none`, 断言变红。逐日期冻结生产时钟实测: **09-08 全绿 → 09-09 两红 → 09-14 三红 → 09-18 五红 → 09-22 起稳定七红**;
  变红的 6 条里 **5 条自称 negative control** ⇒ 守护 `cross_owner` 分类的护栏本身已失效 (恒红与假绿同为零信息量)。
  ⚠️ **生产代码零改动** —— `collect_handoff_multibranch` 的 `now` 形参一直存在 (定义处注释逐字 `tests pin it`), `:726` 也确实透传给
  `filter_layer_h_fresh`; 同目录 `test_collision.py:439/460` 就是正确先例。缺陷完全在 16 个调用点漏用已有注入点。

### Added

- `TestCollectorClockIsPinnedInThisFile` 两条回归锁 —— (1) 该文件每个 collector 调用点必须钉**非 None** 的 `now=`
  (附「扫到 <16 个即红」自守卫, 防正则与代码形态脱节后恒绿; 函数名运行期拼装使断言自身的正则字面量不被自己扫到);
  (2) 最新夹具须落在 `_FIXED_NOW` 的 30 天窗口内 (守「日后有人挪 `_FIXED_NOW` 而不动夹具」)。
  守的是「**第 17 个调用点不会再不钉**」—— 修实例不做类正是本缺陷的成因。

### Verification

- 时间旅行 (冻结生产时钟): 09-14 / 09-22 / 2027 / **2040** 均 23 条全绿 —— 真防腐, 非「把夹具日期往后挪」的治标改法
- 三态负控: 退回 1 个调用点 → 锁 1 红 · 钉成 `now=None` (与不传同语义) → 锁 1 红 · 锁 2 对抗态 (`_FIXED_NOW` +60d) → 红 (非恒真)
- 全量 harness `skills/run_all_tests.sh`: 11 OK / 0 FAIL / 0 SKIP, **2146 → 2148**
- 类级普查 (49 个含绝对日期的测试文件 × 9 个日期, 冻结全部生产模块 `datetime`): 真腐烂仅本文件 7 条

### Notes

- Rule #6: 纯测试文件改动, SKILL.md 与 frontmatter `description` 零变动 ⇒ 判据表第一行 (描述性 / AB 不适用) ⇒ **substitute** = 上述 baseline-failing 结构化测试
- 版本号 `v1.73.1` 由 owner 2026-09-12 裁定归本修复, 并发的两条 L2 Spec 顺延
  (见 `.aria/decisions/2026-09-12-v1731-number-awarded-to-issue-194.md`)

## [1.73.0] - 2026-09-08

### Changed — openspec-archive CLI 漂移类级收口 (Aria spec `archive-gate-registration-class-and-skill-drift`)

- **Step 3 改走 `git mv`**: 原「执行 CLI 归档命令 (`openspec archive`)」替换为 `git mv openspec/changes/{change_name} openspec/archive/{YYYY-MM-DD}-{change_name}`。本仓从未安装该 CLI, 原流程描述与实际执行路径长期不符 (类级漂移, SC-1 基线四文件区段外 **15 处 → 0**)。
- **Step 4 由「检测并修正归档位置」改为「归档后位置校验」**: 五条断言 (目标存在 / 源已消失 / 无 `changes/archive/` 残留 / **`{name}/{name}/` 不存在** / `proposal.md` 在该层)。第四条是承重的 —— 实测 `git mv src dst` 在 dst 已存在为目录时**返回 rc 0** 并把源整个塞进 dst 产出 `{name}/{name}/` 这一层; ⚠️ **不能用「proposal.md 存在」替代它**, 因为 dst 已存在的现实成因只有「该 spec 已归档过一次」⇒ dst 里必然已有上次留下的 proposal.md (发布前验证席实测推翻了初版判据)。任一断言红 ⇒ 停止并回滚。Step 3 另加两条前置。
- **Step 5 并入 Step 3**: `git mv` 使源目录必然消失。编号保留 (Step 7 被 `spec_complete.py` 引用, 不重编)。
- **Step 7 SHA 回链**: 占位串 `Step2` → `Step 7` (与唯一生产者 `_build_d_payload` 对齐, 有 2026-07-22 成文裁定背书); 替换文案改为可验证约束 (7-40 位十六进制); 在**创建/命中 issue 之后**调用 `archive_tracker_verify.py` 校验。
- 同步 `phase-d-closer` 的跨 Skill 声称与两份 README 的 skill 名册行。

### Added — 三个机械兜底探针

- `state-scanner/scripts/skill_md_literal_sync_probe.py` — 守「SKILL.md 复述的占位串 == 生产者产生的那一串」, 三条断言四态实跑; 注册进 `.aria/state-checks.yaml` (`skill-md-sha-backlink-literal-sync`)。
- `openspec-archive/scripts/archive_tracker_verify.py` + 6 个单测 + 4 份冻结夹具 — 给 Step 7 的 SHA 回链一个**断言宿主** (填充动作本身仍无调用宿主, 见 `10CG/aria-plugin#189`)。
- `state-scanner/scripts/check_bare_issue_refs.py` — 守跨仓 issue 引用纪律, fail-CLOSED 判据 + 外置允许清单。

### Removed

- **退役 `keep_changes_copy` 配置项**: 声明接口, 从未有代码宿主实现; 若行使会使同一 spec 同时存在于 `changes/` 与 `archive/`, 被计成幽灵活跃变更并永挂 `pending_archive`。⚠️ 声明接口移除, 已在 handoff 点名请 owner 复议。

### Notes

- Rule #6 AB 照跑 (`description` 变动 ⇒ 第二行零裁量), 结果存 `ab-results/2026-09-08-v1.73.0-archive-skill-drift/`。**实测对本改动零区分力** —— 六项改动无一被现有 expectation 承接, 其中 `description` 因评测台构造 (ARM 被直接喂 SKILL_MD 路径) **永远测不到**。不把「跑过了」当「验过了」, 套件缺口见 `10CG/aria-plugin#190`。
- 版本号取号避开并发轨 `10CG/Aria#195` / `10CG/Aria#199` 正在争的 `v1.71.2` / `v1.72.0` (E-4 三腿实测)。

## [1.71.1] - 2026-09-06

### Fixed — 归档闸门把 `.aria/state-checks.yaml` 误判为「非运行时调用面」⇒ 误报高置信死代码

`spec_complete.py` 的引用分类器 (`_classify_file_occurrence`) 三个判据都不认
`.aria/state-checks.yaml`: `_is_hooks_or_config_path` 只认 `hooks.json` 与
`.aria/config.json` (注释明写 Deliberately NARROW), `_is_ci_workflow_path` 只认
`/.github/` 与 `/.forgejo/` —— 于是它落进「非 CI yaml = 声明意图非运行时调用面」被归为
prose。而该文件其实是**本仓 custom-check 注册表**, state-scanner Phase 1.11 每次扫描都真
实执行其 `command:` 字段, 与已在白名单里的 `hooks.json` / `.aria/config.json` 是同一性质。

**后果**: 「交付物含 CLI 脚本、且只由 `.aria/state-checks.yaml` 调用」的符号会被判成
「有 Python 定义 ∧ 零生产引用」= 高置信 dead-code-on-arrival ⇒ `verdict=block` ⇒ **拦停归档**。

**实证** (2026-09-06, Spec `a1-entry-claim-duplicate-work-guard` 的 D.2): 唯一 blocking
reason 是 `symbol 'coordination_probe' has zero production semantic reference`, 而
`coordination_probe.py` 正由本文件的 `coordination-gate-invocation` check 每次扫描执行,
且该 check 当日为 **pass**。

**处置**: 新增判据 `_is_aria_check_registry_path`, 与 CI 分支并列接入 yaml 支; 判据同为
**字面脚本路径匹配** (`_literal_script_path_match`) —— 仅在 yaml 里提一句符号名不算 alive,
故本改动**只减少 block, 不放行真死代码**。

**影响面实测** (改前/改后各跑一遍全部 7 个活跃 + 12 个近期归档 Spec, 共 19 条): 只有
`a1-entry-claim-duplicate-work-guard` 从 `block` 变 `warn`, 其余 **18 条逐字不变**。

**Rule #6**: 纯代码, 零 SKILL.md / description 变更 ⇒ 判据表第一行「描述性」⇒ substitute
(SC 级 baseline-failing 结构化测试) 而非跑 AB。新增 `tests/test_spec_complete_state_checks_yaml.py`
4 条, **基线三态亲跑**: 改前 2 红 2 绿, 改后 4 绿; 两条负控 (只提名字不给脚本路径 / 其它非 CI
yaml) 钉住「不放行真死代码」。首版夹具红在 `ambiguous` 而非 `dead` (stub 不含符号名 ⇒ 走不到
「有定义」支), 已按真实文件形态修正后复现出 `dead`。测试 2107 → **2111**。

Level 1 (bug 修复, 无 Spec) —— 同一文件同一分类器的直接先例: v1.69.1 `c98646e` 补 `.json`
分支 (Aria#192), 亦为 Level 1 carry 批。

## [1.71.0] - 2026-09-06

### Added — A.1 入口重复劳动闸门 (Spec `a1-entry-claim-duplicate-work-guard`, 主仓 `openspec/changes/`; 立项 issue `10CG/Aria#174`; 档位 MINOR = 2026-09-01 技术裁定 §H1a)

治的是「两个 AI 容器对**同一个 issue** 各自起草 Spec、各跑数轮审计闸门、互不知情, 直到一方 ship 才发现」——**已发生 5 次**, 且第 5 次是提出这条纪律的人在提出后的第二天自己违反了它。根因: 既有的 Layer L 认领只在 **Phase B 入口**起效, 而重复劳动在 **A.1 起草**时就已经发生 —— 闸门审的是产物质量, 不审产物是否该存在。

- **A.1 入口认领 (双落点)**: `phase-a-planner` 与 `spec-drafter` 两个 SKILL.md 各新增「前置: REQUIRE claim (A.1, MUST)」段 —— 起草前先认领, 检出重叠即请裁。两处都要: 任一处漏掉即可绕过。
- **`phase1_gate.py --heartbeat-only`** (新模式): 只延长本容器已有 active claim 的寿命, **刻意不是 gate run** —— 无 reconcile、无 7a–7d 分支、自己不 fetch、不建新 claim, 使长会话不被 `SWEEP_TTL` 从底下扫走。退出码恒 0 (刷不到东西是观察, 不是闸门失败); 遥测走独立 `heartbeat` 分区**不进 production**, 否则高频心跳会把 `coordination_probe` 的「闸门确实被调用过」信号淹成橡皮图章。
- **`phase1_gate.py --include-terminal`**: 把终态 claim (done / abandoned) 也纳入重叠检测, 并输出 `unknown_schema_claims` 计数 —— A.1 要回答的是「同一个 issue 是不是**已经有人做完了**」, 不只是「现在有没有人在做」。默认 `False`, Phase B 既有语义逐字节不变。
- **`lib/identity.py::get_container_uuid()`**: 与 `get_container_id()` 同文件、同再生与回退语义, 唯一区别是忽略 `label` 恒取 `uuid` 段 —— label 会随 git 提交身份漂移, uuid 不会。
- **`lib/claim_lifecycle.py::heartbeat_by_track()`**: 按 track_id 定位并刷新本容器的 active claim (session 无关)。
- **输出 JSON additive 键 `linked_issue_overlap_error` / `fetch_degraded`**: 让「重叠检测没跑成」与「跑了没重叠」可分辨 —— 零证据不得当正证据。
- **`config-loader` 新键 `state_scanner.coordination.unattended`** (默认 `false`): 决定 A.1 检出重叠时向谁请裁 —— `false` 经 `AskUserQuestion` 请人裁; `true` 零 AskUserQuestion, 改写「待复议」记录 (Layer 2 自主运行时用; 取值路径 = aria-runner 容器镜像内的 `.aria/config.json`)。**不得以「AskUserQuestion 当前是否可用」做运行期推断** (D15): 有没有人可问是**配置事实**, 不是运行期观测。A.1 入口认领与 `--heartbeat-only` 同受 `coordination.enabled` 管辖, `false` ⇒ 两者皆零调用。
- **carry-id 口径统一三处** (D13): `phase-b-developer` B.0 / `branch-manager` / `phase-d-closer` D.2b 的 carry-id 占位串一律取「A.1 认领时派生的那一串」并逐字节复用, 消除 B-entry 认领与 D.2b 释放对不上的断链。只改占位串**取值口径**, 不改 Phase B 闸门的调用形态与参数。
- 测试 **5 个新文件 / +1537 行** (`test_a1_entry_gate_cli` 538 · `test_coordination_default_lockin` 320 · `test_heartbeat_by_track` 315 · `test_heartbeat_only_cli` 236 · `test_identity_container_uuid` 128), 另 `test_coordination_no_push` 增补。

### Changed

- **`phase-a-planner` / `spec-drafter` 两 skill 的 `allowed-tools` 扩权** (owner 2026-08-22 裁定 (a)): A.1 入口需调 `phase1_gate` CLI, 并在检出重叠时 `AskUserQuestion` 请裁, 原权限面不够。这是**能力面扩大**, 也是本版定 MINOR 的主要依据之一。

### Rule #6 (基准测试)

六套件全跑完 —— **6 套件 / 31 eval / 66 臂 / 67 份 grading**。全部产物在主仓 `aria-plugin-benchmarks/ab-results/2026-09-05-v1.70.0-a1-entry-rule6/` (`RESULT.md` / `SCORES.md` / `DEFECTS.md`)。

- **定向 fixture (7 条) 是唯一有效度的数字**: with **45/45** vs old **16/45**, delta **+0.644**。分套件 `phase-a-planner` 25/25 vs 13/25 · `spec-drafter` 14/14 vs 1/14 · `state-scanner` 6/6 vs 2/6 —— 三者各自成立, 不靠单条撑起。
- **回归面判定为「未被有效测试」, 不是「已验证无回归」。** 机械分 85/110 vs 82/110 (+0.027) **不作任何结论依据**: 110 条回归断言里大面积恒真, 且四处方向性错误 —— 其中两处**奖励了错误行为** (拒绝虚构进度记录得 0/3 而编造记录得 3/3; 拒绝拿别的套件顶替验证反被扣分)。「无回归」这个判断成立, 但证据来源是主控手工横向比对, 不是断言。
- 跑动中按预注册规则补过一次指令面缺陷 (纯增 **+16/−0**, 断言未动): 两个 SKILL.md 漏抄 `proposal.md:277` 的成文要求, `spec-drafter` 缺整段 overlap 分档。

### 已知限

- **套件缺口未开单**: `phase-a-planner` / `spec-drafter` 对 A.1 入口认领编排行为**零覆盖**, 本版靠定向 fixture 补。同族 `aria-plugin#117` / `#127`, 独立 issue 待开。
- **AB 套件 24 条缺陷** (`DEFECTS.md`): A 节四条「断言奖励错误行为」**会持续污染后续所有 AB**, 优先处置。
- **7 项执笔侧流程判断待 owner 复议** (proposal 闸门状态表, Rule #10): 其中 #2「carry-id 采 editlist 选项 A 不算动 Phase B」经 R3–R5 三轮未被推翻, 但 owner 从未显式确认。
- `unattended=true` 分支的 Nomad env 三腿契约属 follow-up (`10CG/Aria#196`)。
- `resilient_push` 的 non-FF 恢复路径**结构上必失败** (`aria-plugin#169`) —— 2026-09-05 dogfood `--heartbeat-only` 时生产实撞 + 离线三态负控确认; 属本 cycle 之外的新发现。

## [1.70.0] - 2026-09-06 — owner-container-identity-key-and-collision-parser (owner 裁定 D5: §2.3.5 对采用方是行为变更 ⇒ MINOR)

### Fixed
- **state-scanner `lib/collision.py`** — Layer H `owner-container` 解析改为**两段式** `<owner>/<container-id>` (Aria #193 / aria-plugin#135 缺口 3): 旧三段式读法把 owner 段当 container、container 当 session, 同一机器的 git 身份漂移被判成 🟡 `self_multi_container`, 而真正的两人两机 `cross_owner` 从未可达。
- **判定按 `identity_key`** (session-handoff.md §2.3.5 **实质变更**): uuid 容器 = 一个身份 (多 owner 串折叠), 主机名容器保留 owner 段; `≥2 identity_key` 且非空非 `unknown` owner 集合 `≥2` → `cross_owner`, `≤1` → `self_multi_container`。dedupe 键随之改为 `(track_id, identity_key)`。
- **D-0(a) 族键**: `track_to_claim_record` 对 `<slug>-<8hex>` 形 track-id 剥尾段, a1-entry 风格双容器同一件事可达 🟡/🔴 (仅 Layer H 分组, 不动 frontmatter / carry-id / Layer L)。
- **D-3(a) 新鲜度窗口**: `lib/constants.py::LAYER_H_ACTIVE_WINDOW_DAYS = 30` + `lib/collision.py::filter_layer_h_fresh` 单一实现, collector 与 track_board 同用; 2026-05..07 残留 `active` 行不再制造永久 collision (冻结语料 996 行: 改前 1 组 → 改后 0 组, 机械归因全部 stale #182)。
- **track_board** 对两段式串回显原串 (旧: 查表键 `""` vs `"unknown"` 失配, 打印 `unknown/...`)。

### Added
- `tracks_multibranch.collision.identity_advisories[]` (**恒存在**, 空为 `[]`): ⚪ `same-identity-multi-owner` — 同一 uuid 容器在 handoff 全集出现 ≥2 个 git 身份 `{identity_key, owners[], first_seen, last_seen}`, 信息级, 不计入 collision; track_board 渲染 ⚪ 段。
- `lib/identity.py::get_container_label()` 只读 accessor (S1: `get_container_id()` 仍 label 优先, 不 flip); `container-id` 文件头注释改为 S1 实况措辞。
- T3b 迁移 inventory (S1 语义): `phase1_gate` / `release_gate` 输出 additive 键 `label_migration` (`{label, active_claims, message}` 或 `null`), label 非空即告警, 无抑制。
- 测试: `tests/fixtures/handoff-tracks-frozen-2026-09-05.json` + `freeze_corpus.py` + `test_collision_frozen_corpus.py` (SC-6/SC-11) / `test_track_board_advisories.py` / `test_identity_label.py` / `test_migration_inventory.py`; `test_collision.py` 16 → 28 用例。

### Changed
- 文档: `references/state-snapshot-schema.md` (collision 字段 + dedupe 键语义) / `RECOMMENDATION_RULES.md` rule 1.54 / `references/rules/advanced-rules.md` / `references/layer-l-integration.md` / `references/phase-1-collectors.md` / `templates/session-handoff.md`; standards `session-handoff.md` §2.3.1 三态 + `identity_key` + 族键句, §2.3.5 三行判据表 (Amended), 新增 §2.3.9 AI runner 提交身份。

## [1.69.1] - 2026-09-04

### Fixed — spec-drafter 落点路径 (Rule #5) + hunk A 措辞 (B8) + spec_complete 符号分类器 `.json` 分支

Level 1 carry 批 (2026-09-02 / 09-04 两份周期 handoff §2 的 M1 / M4 项), 三处独立修复:

- **spec-drafter 起草落点勘正为本项目仓 `openspec/changes/`** —— 旧文**四处**字面写 `standards/openspec/changes/`: `SKILL.md` A.1.4 生成路径 + Level 2 预览的 `Location:` 行 + `LEVEL_GUIDE.md` 示例 1/2 (三条路径) + `LEVEL3_TEMPLATE.md` 存放说明。它与不可协商规则 #5 (「项目变更放本项目 `openspec/changes/`, 不放 `standards/`」) 直接冲突, 历史上 5 个评测 run 各自独立发现并 override 过。A.1.4 另补三行 why (standards 是共享子模块, 写进去等于该变更对所有采用方可见且无人拥有)。
- **hunk A 措辞软化** (2026-09-01 决策单 B8 的 carry 项): 「**必须**含 `Linked Issue` 字段, 与 SOT 模板头部**逐行对齐**」→ 「**必须**含字段; 字段**顺序建议**与模板一致 —— 从模板起草时自然满足」, 并新增一段 why: **位置不影响机械判定** (check 按 E0 取文档序第一条 depth-1 命中, 不限行号; 「只扫头部 N 行」的加固已被真实语料实测否决)。B8 当时判定该改动属处方性指令面 ⇒ 须 Rule #6 照跑 AB, 故延后至本批与路径勘正合并成一次 AB。
- **`spec_complete.py` 符号分类器补 `.json` 分支**: 数据型 JSON (AB eval 套件 / 结果快照) 与非 CI yaml 同归宿 = 声明性数据, 不是运行时调用面; 真正的注册面 (`hooks.json` / `.aria/config.json`) 仍由上游分支先行拦截, 以字面脚本路径发起调用的 JSON (package.json scripts) 仍算 alive。**根因** (实测): `.json` 此前落通用「代码性」分支, 文本先过 `_strip_comments_and_docstrings` —— 该函数按 `#` 截到行尾, 而 `#` 在 JSON 里从不是注释; 一条含 `#` 的长串 (eval prompt 里的 `aria-plugin#122` / `### Round N`) 被截断后引号不再闭合, `_strip_string_literals` 状态机失步、不再剥除该串。**承重细节**: `#` 必须落在符号**之后**才复现 (落在之前会把符号一起删掉)。

**Rule #6**: 路径 + hunk A 两处是处方性运行时指令面 ⇒ **照跑 AB** (`ab-suite/spec-drafter.json` v1.4.0): with_skill **16/16** vs old_skill **13/16**, delta **+0.19**, WITHOUT_BETTER 0, 四 eval 八臂形态全 descriptive。区分力全部来自本批新建的定向 fixture **eval 4** (`level2-proposal-location-rule5-TARGETED`, old 1/4 vs with 4/4) —— 原 3 个 eval 对落点路径面零覆盖 (判据表第三行), 套件缺口随该 eval 一并闭合, 不另开 issue。eval 3 的「头部四行顺序」断言在 with 臂**未因软化而回归** (5/5)。结果: `aria-plugin-benchmarks/ab-results/2026-09-04-v1.69.1-spec-drafter-rule5-hunkA/`。分类器改动为描述性 ⇒ **substitute**: `test_spec_complete_json_branch.py` 8 条, 对 v1.69.0 实测 **5 红**。

**测试**: state-scanner `run_tests.py` **1475** 全绿 (1468 → +7; 另 1 条在同文件内)。

> ⚠️ **Aria#192 未闭合, 本条只修了它的一半**: 该 tracker 报的症状是探针 Spec 归档时 gate 报 `warn`。本次修掉的是**误分类** —— 并且实测发现基线上还藏着一个**假 alive** (`descriptive` 只出现在 JSON 散文串里却被判 `code_reference`; 假 alive 会掩盖真死代码, 比假 warn 危险)。但归档 gate 在该 Spec 上**仍报 warn**: 符号落到另一条独立的 fail-toward-warn 分支 (`no Python definition for '<sym>' — not code, cannot be dead-code`), 且 claim 从 1 条变 2 条 (假 alive 被摘除后如实浮出)。真正的根因是「从 tasks.md 声称行里抽出的反引号词 (`not_established` / `descriptive`) 本来就不是代码符号」, 属符号**抽取**层而非文件分类层。证据与再定范围已回写 Aria#192。

## [1.69.0] - 2026-09-03

### Added — audit-engine per-round 竞品 spec 探针 (Spec `sibling-spec-probe`, 主仓 `openspec/changes/sibling-spec-probe/`; 母 Spec `a1-entry-claim-duplicate-work-guard` §4 拆出, owner 2026-08-30 批准; 2026-09-01 P11 = 扩 / 档位 = MINOR)

- **`skills/audit-engine/scripts/sibling_spec_probe.py`** (新建, `scripts/` 目录新建, stdlib-only): 每轮审计入口扫远端仓**已落盘**的 proposal 语料 (`openspec/changes/*/proposal.md` + `openspec/archive/*/proposal.md`, enforced remotes × 全部 `refs/heads/*`), 与 claim 通道无共享失效模式 —— 对方没走认领或已 ship 归档时唯一还能把「这件事别人做完了」摆上台面的证据通道。四态 (姊妹纯函数 `state-scanner/lib/linked_issue_field.py`, 一条 E0–E6 都不复制) → 层分派 `canonical` / `none_sentinel` / `url_fallback` / `no_token_no_url` / `no_field` / `bad_token_union`; 键 `("k", <repo>, <n>)` (经 `normalize_linked_issue`) 或 `("r", <原串>)`, 集合求交; SC-19 常量黑名单 (SOT placeholder + 哨兵) 与姊妹同源。remote 集合取 `git remote` 配置面经 `resolve_enforced_remotes` (skill 级 → 顶层继承); 默认分支**只认** `git ls-remote --symref` (fail-closed, 不猜 master/main); `fetch --no-tags --prune` 进私有命名空间 `refs/aria/sibling-probe/<remote>/<branch>` (不动 `refs/remotes/*`, 不读 FETCH_HEAD, 不复用 remote_refresh 缓存), 每 git 子进程 30s, fetch 腿 ≤2 次。P11 分支维: `for-each-ref` 枚举 (默认 ref 先 + 字节序), 非默认 ref 数 `MAX_REFS_SCANNED=100`; 默认 ref 已归档同名 (`archive/<YYYY-MM-DD>-<spec_dir>/`, 日期前缀精确) ⇒ 分支副本视为陈旧跳过; (remote, corpus, spec_dir, key) 跨 ref 去重, `hits[].refs` 字节序。**Amendment A1**: `MAX_PROPOSALS_SCANNED=1000` 按**唯一 blob** 计 (ls-tree 默认格式取 sha, 同 blob 分类一次) —— 本仓 origin 9 分支 (ref, path) 1097 行 vs 165 blob, 逐行计数会让 cap 在宿主仓恒触发 ⇒ 每轮恒「未能核实」。stdout 恰一个 JSON (十二字段 `schema_version` / `probe` / `status` / `reason` / `verdict` / `own_spec_dir` / `own_layer` / `own_keys` / `remotes` / `hits` / `caps_applied` / `elapsed_ms`); `verdict` 一等字段 (`sibling_found` 当 hits 非空, 即使 degraded / `no_sibling_found` 仅覆盖完整且 own_keys 非空 / 其余 `not_established`), 消费方不得从 `hits == []` 推断; exit 0 = 有定义的判定 (含 degraded / skipped), 非 0 仅探针自身失败; no-silent-caps 三件套; `error_kind` 封闭集合 (照 `fetch_gate._classify_error` + `timeout` / `no_symref` / `bad_symref_prefix`), git 原始 stderr 永不回显 (Rule #7)。真仓实跑: 双远端 ok, origin 唯一 blob 155 / 9 ref / 陈旧 15, 41s。
- **`skills/audit-engine/tests/test_sibling_spec_probe.py`** (新建, `tests/` 目录新建, 104 条 unittest, `run_all_tests.sh` 自动纳入): SC-1~15 / 17~25 (SC-16 行为类无代码宿主, 由 AB 覆盖); 注入式 git runner (按 args 分派) / subprocess CLI 三终局十二键 / Rule #7 哨兵 / 主仓 `cc1bdef` 147 篇四臂 (行首 133/13/1 簇 3; 宽松 14 含假阳性; 仅头部 10/1 簇; 合成围栏夹具) / SC-21 干净子解释器 import 顺序; 四个坏实现负控亲跑均红 (只扫 changes / 只枚举默认 ref / 层 2 触发改「集合为空」/ import 块反序)。
- **指令面** (Rule #6 处方性): `references/execution-modes.md` Convergence 与 Challenge 两围栏块各插逐字两行「每轮入口」调用串 (SC-17 计数恰 2; 下游 Level-3 走 Challenge 不漏) + 新节 `## 竞品 spec 探针 (per-round 入口)` = 契约权威版 (十二字段 / verdict 表 / exit / 三档措辞 / 消费方 fail-closed 义务); `SKILL.md` 新小节「per-round 入口探针」(与 Step 0「Round 1 前一次性」显式消歧, 不沿用 Step 编号; α 每轮调用并渲染进 `### Round N` / β `not_established` · exit≠0 · 非 JSON ⇒ 「未能核实」而非「无竞品」; 不阻断 / 不改 verdict / 不改收敛); `references/report-format.md` Round 1/2/N 模板 `- Sibling probe:` 行 (🔴 检测到 N 份同 issue 的竞品 Spec (含 M 份已完成的 Spec) | 已完整扫描, 未发现同 issue 竞品 | 未能核实 (原因: <reason>))。
- **Rule #6 照跑**: 主仓新建 `aria-plugin-benchmarks/ab-suite/audit-engine.json` (α/β 两 eval, descriptive, 经 /skill-creator eval 流程; version.yaml 1.3.0, 32 skill / 76 case 程序化重算); AB 实跑 with_skill **8/8** vs old_skill (v1.68.2 快照) **3/8**, delta **+0.62**, WITHOUT_BETTER 0, 四臂 descriptive 形态一致 —— `aria-plugin-benchmarks/ab-results/2026-09-03-v1.69.0-sibling-spec-probe-rule6/`。
- **不改** `skills/state-scanner/**` (只 import 其已 ship 契约); `audit-engine/` 下不新建 `lib/` / `collectors/`。已知限: 私有 ref 命名空间无 GC (每 remote/branch 一条, 量级小); `MAX_PROPOSALS_SCANNED` 对第三方仓未验证 (刻意不做 config key); 本 Spec 自己的字段是哨兵 `none` ⇒ 对本探针永不命中 (设计如此)。

**含 [1.68.2]** (下方 PATCH, 同批 ship)。审计: post_spec R1–R6 / post_planning R1–R4 CONVERGED (主仓 `.aria/audit-reports/post_planning-R4-*-a1-entry-combined-*`); B 期技术裁定 D1–D6 见主仓决策单 `2026-09-01-a1-entry-h1-h6-technical-rulings-product-vs-technical-split.md` §2026-09-03。

## [1.68.2] - 2026-09-03

### Fixed — state-scanner `linked_issue_field_probe.py` 第二轮加固 (Aria PR #190 pre_merge 收敛审计 R2/R3/R5 carry, 决策单 2026-09-01 §C7 / §C9 / R5 行 + 2026-09-03 D2; 零 SKILL.md 指令面变更)

- **`--emit-arg` 不再静默改写实参** (R2 `2ed89c8a`, 候选内最高优先): `sys.stdout.reconfigure(errors="replace")` 只在 check 模式生效; `--emit-arg` 输出遇 stdout 编码无法表示的实参 (非 ASCII repo slug × `PYTHONIOENCODING=ascii`) ⇒ stderr 说明 + exit 2 + stdout 空 (E6「探针自身失败 ⇒ 非 0」); v1.68.1 输出 `10CG/??#1` exit 0。
- **作用域枚举 fail-CLOSED** (R3 `4a675f17`-(i) + C9-补): `Path.rglob` 换 `os.walk(onerror=…, followlinks=False)`; 不可枚举的目录 ⇒ `<dir>:- UNREADABLE <Exc> (目录无法枚举, 按违规计)`; 符号链接目录 ⇒ `<dir>:- SYMLINK 目录不跟随 (按违规计)` (按链接自身路径报, 不报目标); `openspec/changes/` 自身不可读 ⇒ `FAIL` 而非 `##SKIP##`; 同名目录 `proposal.md` 仍 `UNREADABLE IsADirectoryError`。v1.68.1 前三种情形都让 proposal 从作用域消失后报 `OK` (fail-OPEN by omission)。
- **陈旧守卫不 traceback** (R2 `ae4f1c9f` / R3 B3): `openspec/archive/` 不可枚举 ⇒ 该条按 (a) 并 stderr 警告; 在册 slug 目录不可 stat ⇒ 不判陈旧 (作用域枚举已报 UNREADABLE)。
- **白名单条目归一用 `posixpath.normpath`** (R2/R3 `4a675f17`-(ii)): `./` 中缀 / `/.` 后缀 / `//` / `a/../b` 全部收干净; 文件按 `utf-8-sig` 读 (BOM 不再污染首条目)。

**测试**: `test_linked_issue_field.py` 53 → 59 条 (`TestV1682ProbeMinors` 6 条, 对 v1.68.1 探针实测 **6/6 红**); state-scanner `run_tests.py` 全绿。rule6_note: 纯代码 + 测试, 零指令面变更 → substitute (决策单 2026-09-03 D2)。**未随本 PATCH**: spec-drafter hunk A 措辞软化 (B8, 处方性 ⇒ Rule #6 AB 照跑, 并入 M4 A.1.4 路径勘正批次) / 归档 proposal §4 六臂表 `UNREADABLE` 回写 (文档批次) / 新 check 专属测试 C6 (主仓 state-check 基建)。

## [1.68.1] - 2026-09-02

### Fixed — state-scanner `linked_issue_field_probe.py` 加固 (Aria PR #190 pre_merge 收敛审计 R1 清账, aria 侧; 零 SKILL.md 指令面变更)

- **白名单条目归一**: `strip` + 去 `./` 前缀 + 去尾斜杠 + 去重 (首现胜), **同一归一同时用于违规判定与陈旧守卫** —— v1.68.0 两处不一致 (守卫 `rstrip("/")`, 违规判定用原串), 尾斜杠条目 `openspec/changes/foo/` 在册却被报 `NO_FIELD`, 重复条目双计 `m 条在册` (R1 code-reviewer)。
- **不可读 proposal fail-CLOSED**: 作用域内 `proposal.md` 读取抛 OSError (如同名目录) ⇒ 违规行 `<rel>:- UNREADABLE <Exc> (无法读取, 按违规计)` 计入 `FAIL <k> 项`, 不再 traceback + 空 stdout; 白名单文件不可读 ⇒ 视为空集并末行注明。
- **archive 陈旧判定不用 glob**: 改为目录名精确后缀 `-<slug>` 匹配, slug 含 `[ ] * ?` 不再改变语义。
- **stdout 非 UTF-8 宿主不崩**: `sys.stdout.reconfigure(errors="replace")` (CJK 状态文案退化为 `?`, 首行前缀 `OK`/`FAIL`/`##SKIP##` 不变); `PYTHONIOENCODING=ascii` 实测 exit 0。
- **`root` 位置参数与 `--emit-arg` 互斥** (argparse error, exit 2), 不再静默忽略 root。
- 注释: 去掉对 session 本地契约文件的引用 (随 plugin 分发的代码不指向不可达文档); `is_sentinel` 导入注释改为真实用途 (旧版 lib 缺该符号 ⇒ 整体 import 失败 ⇒ `##SKIP##`)。

**测试**: `test_linked_issue_field.py` 48 → 53 条 — SC-5(d) 降级夹具改为复制**完整** `lib/` 只删 `collision.py`, 并先断言 `import lib.linked_issue_field` 的 ImportError 点名 `lib.collision` (R1 qa-engineer: 原夹具真正先炸的是 `__init__.py` 对 `claim_lifecycle` 的导入, 与 collision 无关, 测试自称的场景未被覆盖); 新增 `TestSC5ProbeHardening` 5 条 (对 v1.68.0 探针实测 4 红 1 绿 — 细节行那条是纯覆盖补充); SC-6 (iii) 接受英文表述 (aria-standards 模板 Usage Note 英文化 `ffed204`, TASK-013「不写中文 alias」字面对齐)。state-scanner `run_tests.py` Ran 1462 全绿; 静态 `def test_` 1473 → 1478。

> 口径注 (R1 qa minor): `Ran` 与静态 `def test_` 计数差 16 = `test_collision.py` 16 个模块级 pytest 风格裸函数不被 unittest discover 收集, 本 PATCH 前已存在, 两数并列时不可互换。

rule6_note: 纯代码 + 测试, 零 SKILL.md 指令面变更 → substitute = 上述 baseline-failing 结构化测试 (决策单 2026-09-01 §B 期 B9)。审计报告: Aria `.aria/audit-reports/pre_merge-R1-2026-09-02T131710-919Z-linked-issue-field-availability-*.md`。

## [1.68.0] - 2026-09-02

### Added — state-scanner / spec-drafter: proposal.md「Linked Issue」字段可得性 (Aria Spec `linked-issue-field-availability`; a1-entry 三份同族 Spec 之一, 按 2026-09-01 决策单 §H1 先 ship、各占一号)

- **`skills/state-scanner/lib/linked_issue_field.py` (新建, stdlib-only 纯函数)**: `extract_linked_issue_field(text) -> FieldVerdict` 按 Spec §3 抽取规则 E0–E6 对 proposal **全文文本** (非路径) 求四态 `NO_FIELD` / `NO_TOKEN` / `BAD_TOKEN` / `OK`; 字段名两拼写集合 (`Linked Issue` canonical, ASCII 大小写折叠 `re.IGNORECASE | re.ASCII` / `关联 Issue` alias; 单复数不放宽) 与哨兵集合 (`none` canonical / `无` alias, 判 E3 原始串) 的**唯一代码宿主**; 导出 `is_sentinel()` / `emit_arg()` (E6 四格表: 只有 `OK` 且非哨兵产生 `--linked-issue` 实参)。包内相对 import `normalize_linked_issue`, `collision.py` 零改动 (D4)。是 `sibling-spec-probe` 的硬前置 (owner 2026-08-30 O-4 (i))。
- **`skills/state-scanner/scripts/linked_issue_field_probe.py` (新建, plugin 分发面)**: check 模式 `<root> [--grandfathered <path>]` 扫 `openspec/changes/**/proposal.md` (不扫 `archive/`), 六臂 fail-CLOSED 判据分割 —— 作用域缺失 / 归一 SOT 不可导入 ⇒ `##SKIP##` exit 0; 白名单外任一非 `OK` ⇒ `FAIL <k> 项` + 逐条 `<path>:<line|-> <VERDICT> <细节>` exit 1; 白名单陈旧条目 (a 目录不存在 / b 已归档或不在作用域 / c 已合规) ⇒ `FAIL allowlist 陈旧: <path> (a|b|c)`; 白名单缺省或文件不存在 ⇒ 空集照常判定并末行注明; 其余 `OK (<n> 份在范围内, <m> 条在册)`。白名单是**采用方仓本地数据** (Aria: `.aria/linked-issue-field-grandfathered.txt`), 分发件零 Aria 路径。`--emit-arg <proposal.md>` 模式 = E6 的机械宿主 (stdout 只在 `OK` 且非哨兵时逐字节输出第一个 token 元素, 无换行; 其余空; 失败态 stdout 空 + stderr + exit 2), 母 Spec `a1-entry-claim-duplicate-work-guard` A.1 模板的 `--linked-issue` 实参来源。
- **`skills/spec-drafter/SKILL.md` 两 hunk**: hunk A 新增 `## proposal.md 头部字段要求` (Level 2/3 必填 + 写法三条: code span 形 `<org>/<repo>#<n>` / 多值 `, ` / 无关联逐字 `none` 不留空不删行, `N/A`·`TBD` 非哨兵; 不写 markdown 链接形; 新写用英文 canonical) + A.1.4 一行指针; hunk B `### Level 2 预览` 围栏头部补 `> **Created**:` / `> **Linked Issue**: `{<org>/<repo>#<n>}`` 两行, 与 SOT 模板 (aria-standards `openspec/templates/proposal-minimal.md`, 同批改) 逐行对齐。

**测试**: `tests/test_linked_issue_field.py` 48 条 (TDD: 基线 `d69091d` worktree 上 ImportError 全红; SC-1~6 / SC-7a / SC-8 / SC-9 + 13 个 `_bad_*` 坏实现拒绝矩阵); state-scanner 全量 `run_tests.py` 1457 (Ran) 全绿, 静态 `def test_` 1425 → 1473; `run_all_tests.sh` 9 套件 OK / 1889 tests。

**Rule #6 (不申请豁免)**: hunk A/B = 处方性·运行时指令面 ⇒ 照跑 `ab-suite/spec-drafter.json` 全部 3 eval (id 1 / id 2 expectations +2 / **新建定向 fixture id 3** `linked-issue-field-authoring-TARGETED`), 每 eval 两臂各 1 run + 独立 grader: ship 态环境 12/12 vs 12/12 (零负 delta, 基线经同批新模板得知字段); 对照组 (旧 skill + 旧模板) 基线 eval-2 3/5 / eval-3 4/5 vs 新版 5/5 / 5/5; **无 WITHOUT_BETTER**。套件缺口归并 aria-plugin#117 (comment 20573)。模板 / 探针 / 注册 / 纯函数 hunk 走 substitute (基线红 → 实现后绿逐字留痕)。结果: Aria `aria-plugin-benchmarks/ab-results/2026-09-02-v1.68.0-linked-issue-field-rule6/`。

**已知限**: SC-6 / SC-8 (a)(c) 从 aria 子模块测试读主仓文件, plugin 单独分发时 `skipTest`; 采用方须自行在其 `.aria/state-checks.yaml` 注册该 check (O-3, 与既有 `issue_cache_freshness_probe` / `coordination_probe` 同形; 实测 `CLAUDE_PLUGIN_ROOT` **未**导出到 Phase 1.11 check 子进程, 可移植注册行属另一交付面); fence 状态机三条已知限 (缩进代码块 / 嵌套围栏长度差 / 两层以上 blockquote 围栏); AB 基线在本仓被在制 proposal 语料教会目标行为, skill hunk 的边际效应本轮未证 (RESULT.md §2)。

## [1.67.2] - 2026-08-30

### Fixed — state-scanner: `phase1_gate.py` / `release_gate.py` 推送抑制开关 `--no-push` / `ARIA_COORDINATION_NO_PUSH` (Level 1, 无 spec; Aria 决策单 `2026-08-30-a1-entry-six-rulings-…` 第 4 项)

**症状**: Rule #6 AB benchmark 的 eval 跑在**真实仓、真实 `origin`、无沙箱** (subagent 继承会话 cwd, `AB_TEST_OPERATIONS.md` 与 skill-creator 模板均无隔离); `phase1_gate.py` 第 9 步 `resilient_push` (+ 7a self-resume) 与 `release_gate.py` Step 5 **无条件**推 `refs/aria/coordination`, 且脚本不读 `coordination.enabled` (只在 SKILL.md 层判) ⇒ 评测 AI 走到闸门即向生产协调 ref 写入合成 claim (生产 ref 已有一条 2026-08-02 合成 `audit-test` claim)。审计席曾把推送点误引为 `write_claim` auto_bootstrap —— 实读它是 `bootstrap(..., push=False)`。

**改动**: `--no-push` flag + 环境变量 `ARIA_COORDINATION_NO_PUSH` (`1` / `true` / `yes`, 大小写不敏感; 共享解析 `lib/failure_handlers.py::no_push_requested_by_env`, `resilient_push` 本身不读环境); keyword-only `no_push` 穿 `run_gate` → `_gated` → `_run_gate_impl` (公共签名向后兼容); 本地 claim 写入不变; JSON additive 键 `push_skipped` / `push_skipped_reason` (`cli_flag` | `env_var` | `null`), 跳过时 `push_success=false` 永不 `true` ⇒ 跳过 / 失败 / 未到推送步三态可辨; `release_gate.py` 同套 (`--no-push` / env / `run_release(no_push=)` / Step 5 跳过, `push_skipped` 只在本该 push 却被跳过时为 true)。

**测试**: `tests/test_coordination_no_push.py` 16 条 (TDD: 实现前全红; 负控 `test_c_negative_control_no_flag_no_env_attempts_push` 用硬编码 `push_skipped=True` 亲验会红后还原; bare-remote 地面真值: 远端 ref SHA 只在未抑制时移动); state-scanner `unittest discover` 1409 全绿 (静态 `def test_` 计数 1409 → 1425)。

**已知残留 (待 owner)**: `--no-push` 后合成 claim 留在**本地** ref, fetch refspec 非强制 ⇒ 下一次正常 session 的 FF push 会把它推上远端 (runbook 第 3 条要求跑完先 `git fetch origin +refs/aria/coordination:refs/aria/coordination` 强制对齐; 根治 = no_push 写 scratch ref / harness 跑独立 worktree); benchmark 仍写生产遥测分区 (`_source=production`)。

**同版收入的两个未发版 commit**: `d50f9c3` test(secret-guard): SC-8 性能闸 相对 +50% → 绝对 ms/call 双腿 (owner 2026-08-24 裁定 A); `e1be8f3` fix(state-scanner/tests): 两个 linked-issue-normalization 测试类移到 `unittest.main()` 守卫之前 (直接执行单文件时 19 条不跑, 34 vs 53)。

rule6_note: 纯代码 + 测试, 零 SKILL.md 指令面变更 → substitute = 上述 baseline-failing 结构化测试。运行前置见 `aria-plugin-benchmarks/AB_TEST_OPERATIONS.md` §场景 1「协调 ref 推送隔离」。

## [1.67.1] - 2026-08-23

### Fixed — state-scanner 四缺陷批 (aria-plugin#134 / #149 / #151 / #155; Level 1, 无 spec)

四件都在 2026-08-23 的真实 snapshot 上有活体现场, 修后现场值全部翻转:
- **#134** `tests/test_collision.py` sys.path 顺序倒置 (破 70 天): `scripts/` 改 `append` 不抢占 skill root, 单模块 `pytest` / `run_tests.py collision` 由 ImportError 转绿。全量 pytest 仍 2 collection error = 两个同名 `lib` 包冲突 (#160, 另案; 官方闸门 `run_tests.py` 全绿)。
- **#149** audit collector 按 mtime 取 latest 不分聚合/单席: 改为只认 `*-aggregated.md|*-aggregate.md` 候选, 按文件名时间戳 (恰 13 位 epoch / ISO 日期+时间, 时间段坏则退化日期精度) → 轮次号 (`R<N>` / `R5.5` / `FINAL`=+inf, 同 spec 同 token 平手用) → mtime 三级取最新; 无候选 `last_audit=None` 不退回单席; additive `last_audit_selection {method, ordering (三态), candidates_scanned, aggregate_candidates, unparsed_timestamp, selected, tie_break}`。现场: 无 frontmatter 的 `*-audit-trail.md` 被当 latest 读出全 null → 正确选到最新聚合。
- **#151** architecture collector Parent PRD 正则不吃 `**Parent PRD (v1)**:` 限定词: 允许线性括号限定词 (加粗闭合前/后均可; 嵌套不支持 — 第二轮曾引入 `(a*)*` 灾难回溯已撤并加 40 层未闭合括号守卫测试), 多条收集 additive `parent_prds[]` (`parent_prd` 保持首条), `chain_valid` = 至少一条 resolve (链接形态查磁盘, 去 `#fragment`/`?query`, `<dest>`/三种 title; 裸文本/URL 保持既有语义); 负控 `Parent PRD v1:` / `Parent PRDs:` 不命中。现场: 主仓架构文档两条 `(v1)`/`(v2)` 链 → `chain_valid` False → True。
- **#155** tracks_multibranch collision 把已终结轨的历史 handoff 当活跃: collector 侧 `dedupe_latest_per_track_container` 按 `(track_id, owner/container)` 取 `updated_at` 最新一份再分类 (四级确定键 parse_ok/updated_at/filename/branch; legacy 透传; session 段不参与; **不碰 `lib/collision.py`**), `renderers/track_board.py` 复用同一函数 (看板与 collector 同源), additive `collision.dedupe {input_tracks, after_dedupe, legacy_passthrough}` 仅真折叠时出现; `tracks[]` 本体不变。现场: 碰撞 2 组 → 1 组 (残余为 track-id 改写形态, 非本 issue)。

测试: state-scanner 1312 → 1367 (`run_tests.py` 全绿); 每件经 qa RED → be GREEN → code-reviewer 反驳 (对抗坏实现 monkeypatch) 三轮, 最后一轮主控收口; schema 文档 audit / architecture / tracks_multibranch 三段 + `rules/operations.md` `basic-rules.md` 同步。

rule6_note: 纯 collector 代码 + 测试 + 描述性文档, 零 SKILL.md 指令面变更 → substitute = 上述 baseline-failing 结构化测试 (每件含对抗坏实现负控)。

## [1.67.0] - 2026-08-23

### Added — state-scanner: `linked_issue` 跨格式归一比较 (Aria spec `linked-issue-normalization`, Aria#177 相关)

**症状**: `lib/collision.py::linked_issue_overlaps` 用裸字符串 `!=` 比较 `linked_issue`, 而生产 claim 里三个格式族并存 (`aria-plugin#122` / `10CG/aria-plugin#122` / `10CG/aria-plugin #122`) ⇒ 跨格式认领同一 issue 互相认不出, 返回 `[]` 与「真没人在做」不可区分 (已 ship ≠ 能用)。

**改动** (`lib/collision.py`):
- 新增导出 `normalize_linked_issue(value) -> (repo_basename, int) | None`: 按最后一个 `#` 拆; 各段 `strip()`; basename 取 `/` 后最后一段, `.`/`_` → `-`, `casefold()`; number 按十进制 `int` (前导零不影响); `org` 不参与 (fail-toward-reporting)。不可解析三类 (无 `#` / `number_str` 非 `isascii()+isdigit()` 或超 `sys.get_int_max_str_digits()` (limit>0) / basename 空) → `None`。
- `linked_issue_overlaps`: 双方可解析 ⇒ 归一键相等; 否则回落原串精确相等 (绝不因解析失败静默放行); 一条畸形 `linked_issue` 不再毒死整批 (存在性守卫先于 unpack)。签名 / 返回 schema / 原串回显不变。
- **已知限 (不冒充覆盖)**: 截断型别名 (`aria-orch` vs `aria-orchestrator`) **不**归一; `a.b` 与 `a-b` 恰为两个真仓时会误配 (advisory 多一行告警, 人工凭回显原串甄别)。

**文档**: `claim_schema.py` 字段文档 (归一键 + 终态集 `done/abandoned/unknown` 不含 `yielded`); `SKILL.md:176` 括注补比较规则 (仓名最后一段 / 大小写与首尾空白不影响 / `./_` 视同 `-` / org 不参与 / 回落)。

**测试**: state-scanner `test_release_by_track.py` +19 方法 (SC-1..15 经生产 `linked_issue_overlaps` 取证, 基线 RED/GREEN 分布与 Spec 表一致; SC-12 导出契约); 既有 34 个 test 方法零改动; `run_all_tests.sh` 7 OK / 0 FAIL。

rule6_note: `collision.py` / `claim_schema.py` docstring 走 substitute (冻结报告 `.aria/repro/archive/sc-baseline-linked-issue-normalization-REPORT.md`, 基线 16/16); `SKILL.md:176` 括注**照跑 AB** (state-scanner 全套件 11 条零回归 + 定向 eval-12 基线 2/5→3/5 vs 新版 4/5→5/5, `aria-plugin-benchmarks/ab-results/2026-08-23-v1.67.0-linked-issue-rule6/`); 门范围披露 (未跑 Tier 1 全量) 见 Aria `.aria/decisions/2026-08-23-rule6-ab-scope-single-skill-disclosure.md`, 套件缺口 #157, convention aria-standards#17。

## [1.66.5] - 2026-08-23

### Fixed — aria-plugin#152 pre-merge gate: 「零 run」显影为 `not_found` + `no-run-for-branch` 提前交人, 不放行

**症状**: 新分支首推 × paths 过滤 workflow ⇒ Forgejo 不建 run ⇒ backend 把零 run 与 run 未完同映射 `pending` ⇒ gate 恒 `wait` 到 1800s 且被误诊为 runner 停摆 (2026-08-20 现场)。owner 裁定 A′ = 显影 + 处方, **不归 `not_applicable` 放行** (那是 Rule #8 fail-open)。

**backend / gate** (`ci_backends/aether.py` + `pre_merge_gate.py`, 同 commit 落地 — 基线 `compute_verdict([], "not_found")` 返 green, §1 单独落地会变恒 green):
- `_normalize_pr_ci_status([]) → "not_found"` (原 `pending`); `compute_verdict` 新分支 `not_found → verdict=wait` (不论 main in-flight) + `gate_error={"kind":"no-run-for-branch","message":<按 (decision, reason 前缀) 封闭表>,"prompt_after_observations":3}`, `raw_message` 副本通道; 新分支钉在 `not_applicable` 之后 / `main_in_flight_runs` 之前 (位置承重)。
- `_effective_prompt_threshold(cfg)` 唯一校验点 (缺键 3 不 warn; 非 int/bool/<2 warn+3); `DEFAULT_CONFIG` +`no_run_prompt_after_observations: 3`。
- `gate_check`: `_verify_main_branch_exists` 搬迁改名 `_verify_branch_exists` (旧名保关键字包装); `not_found` 时多付一次 ls-remote 做 PR 分支存在性消歧 — 不存在 → 第七个早退 `verdict=fail` + `kind=pr-branch-not-found`; 核验失败 → 继续 wait, message 带后缀; `<pr_branch>` 占位回填 + raw_message 重同步。六个既有早退键集逐字不变 (守卫先落)。
- `path_coverage`: `_parse_workflow.dispatchable` + `dispatchable_workflows[]` (仅 `workflow-trigger-matched` 非空, ⊆ matched); `DISPATCH_VIABLE = True` 裸全局常量 (TASK-0a 活体: dispatch API 在本 Forgejo HTTP 204) ⇒ trigger-matched 档渲染处方 (a) `forgejo POST …/workflows/<basename>/dispatches -d '{"ref":"<pr_branch>"}'`。docstring 勘正 reason 族 9→8。

**workflow-runner** (`gate_state_helper.py` 接进运行时, F7): `write_gate_state(gate_error_kind=)` 单点计数 `no_run_observations` (additive, format_version 仍 1.1); `reset_no_run_observations` / `reset_retry_count`; **CLI** `record / reset / clear` (`--state-file` 与 `--source {production|test}` 必填, exit 2 fail-closed; telemetry `<dirname(state-file)>/gate-state-telemetry.jsonl`)。§wait_recoverable 改为经 CLI 维护 gate_state (非 AI 手写 JSON); **Exit condition 2.5**: `kind==no-run-for-branch ∧ should_prompt` → no-run prompt (处方 (a)/(b)/(c) 由人择一, **AI 不自动执行**), `continue ⇒ reset --observations`; exit 2 `continue` 同时置 `started_at=now`。默认阈值 3 ⇒ 首次 gate 后 ~90s 交人 (实测单次 gate ≈17s ⇒ ≈140s)。

**文档**: SKILL.md §C.2.4 步骤 2.2/4/5/6 + 两配置表 + Output schema (`gate_error` 三类在场 / kind 封闭集 4 / 二维消歧表) + 处方段唯一定义处; traps §六「零 run 不是一种状态, 是几种世界的折叠」(F3/F4/(b) 轴/F6 四坑 + TASK-0a/SC-13 活体证据; 坑计数 7→11); workflow-state-schema / config-loader / runtime-probe-declaration (首个声明者) 同步。主仓: config.template 补 `path_coverage_enabled` + `no_run_prompt_after_observations`, `.gitignore` telemetry 分区, DEC-20260731-001 前向指针。

**测试**: phase-c-integrator 119→148 (守卫 SC-6/SC-7 八变体键集快照 + SC-1..10 + dispatchable + doc-sync 6 条), workflow-runner 22→38 (CLI 端到端, 独立重读落盘); TDD 成对 RED→GREEN 逐 commit; INV-1 同 commit 四合取核验。**活体 SC-13**: branches 过滤结构性零 run ⇒ `not_found`×3 → `should_prompt` 55s 交人 → 处置 (b) 后 15s 转 pending; 归档门 runtime_probe (b) warn → (c) pass。

rule6_note (判据表第三行): 处方段 / Exit 2.5 为处方性指令面, 套件覆盖外 (#127) → 定向 fixture `NEG-4-no-run-for-branch` (catalog v1.2.0) **真跑**: 新 10/10 vs 基线 6/10 (`aria-plugin-benchmarks/ab-results/2026-08-22-pre-merge-gate-no-run-for-branch/`); 发现: 显影/处方是代码侧交付, 基线照抄 raw_message 即得一半, 文档增量在处方 (b) / 2.5 字面出口 / CLI 维护 gate_state。其余描述性 → SC-1~SC-11/SC-14 结构化测试。Spec: 主仓 `openspec/changes/pre-merge-gate-no-run-for-branch` (post_spec R7 + post_planning R5 双 CONVERGED)。

## [1.66.4] - 2026-08-22

### Security — Aria#179 secret-guard: claude 配置文件双平面入清单 + 误报收敛

**背景 (2026-08-09 实发事故)**: `jq -c '{model, env: (.env // {})}' ~/.claude/settings.json` 放行, `env` 节点里的 API token 明文进对话 — 该文件不在任何清单 (Bash 面 reader 列表亦无 `jq`; Read/Edit 面 :546 同缺)。同日另一方向: 敏感名出现在正则 alternation 字面量位置 (`grep -oE '(\.bashrc|…)' <hook自身>`) 被误拦。

**漏报修复 (双平面)**: 新 pattern 行 (12 reader + `jq`) + `python3 -c`/`node -e` 源组扩展; Read/Edit 面 +3 分支; 名组容忍 `./` `//` 分隔变体。**credit 收紧 (claude-config 作用域)**: `| jq '{…}'` 形状 credit 纯形状不查字段名, 对真 JSON 源直接泄 `env` — 收紧模式下仅名字面 (`keys`/`length`/`paths`) / `wc` / `sha*` / `>/dev/null` 族有效, 行级过滤 (grep 锚/`-v`/sed/cut/awk) 一并排除; 判定对 `$seg` 重匹配源名组, 混合源恒收紧无顺序依赖。非 claude-config 源 credit 规则零变化。

**误报收敛**: 前置字符白名单两族 — 全名型 `(^|[[:space:]"'=/])` (shell-rc / claude-config) 与后缀型 (+词字符 `*` `.` `-`, 保 `prod.env` `*.env`), 形态 `READER[[:space:]]+([^|]*PP)?(NAMES)` (可选组解单空格裸名争用), 应用 14 行; `/`-根名 (`/etc/profile` `/.aws/credentials` …) 不套白名单 (前一字符是路径前缀末字符非 basename 边界 — 对抗 review 抓出首版 `cat ${HOME}/.aws/credentials` 漏报回归, 已修)。**行为变更申报**: 新拦截 claude-config 三条目 + 收紧 credit (收紧向); 新放行 = 敏感名在非路径前缀位置 (`(` `|` `\` `{` …) 以及全名型前为词字符 (`x.profile` 不是 `.profile`)。已知限三类 (prose 位置完整路径文本 / 引号定界裸名 / bare-filename·glob 变体) 入 hook 头注释, 走 `# guard:ack:`。

测试 +41 (SC-1..5 baseline-failing 红绿留痕 + 7 条 review 守卫 + SC-19 新族跨段探针, census `family_count` 60→61 过账): **599 (593 无 zsh) 全绿**; SC-8 五档 min 增幅 -83%..+9.2%。Spec: 主仓 `openspec/changes/secret-guard-manifest-precision` (post_spec 2 轮 + post_planning 1 轮收敛, Amendment-1/2)。

rule6_note: hook bash 代码 + 测试 + 文档计数, 零 SKILL.md 指令面变更 → substitute = 上述 baseline-failing 结构化测试。

## [1.66.3] - 2026-08-20

### Security — #153 (L1) Forgejo 凭据响应端点族进 secret-guard

**背景 (2026-08-20 实发事故)**: `forgejo GET …/actions/runners/registration-token` 命令形状无害, 凭据在**响应**里 — 原样进入 chat-visible 通道。PreToolUse 只看命令文本故此前放行; PostToolUse 不能 redact (#91 在案) ⇒ 唯一防线是请求侧拦截。与 `nomad inspect` (v1.23.0) / Aria#170 同类。

新增 3 pattern (端点锚定, 控 #179 问题二那类裸词误报): `runners/registration-token` (repo/org/admin 三作用域) / `/users/{u}/tokens` (POST 建 PAT 返明文 sha1; DELETE 同拦, 维护走 `# guard:ack:`) / `/user/applications/oauth2` (返 client_secret)。`forgejo` 与 `curl` 双命令面。已知残余 FP: bash heredoc/字符串里**引用**这些端点路径会命中 — 讨论文本用 Write 工具或运行时拼装 (同 secret-guard-fp 既有口径)。

测试 +12: 5 block (基线红) + 4 负向/filter credit + 3 SC-19 跨段探针 (新 pattern 同属可跨段族, 2→0 类照 #138 口径申报); census `family_count` 基线 57→60 显式过账。**558 (552 无 zsh) 全绿**; secret-hygiene.md 三处计数同步 (standards `faaede2`)。分层: L2 wrapper 响应侧脱敏 = Aether#317, L3 PostToolUse tripwire = #154。

rule6_note: hook pattern 变更非 skill 指令面, AB 不覆盖; substitute = 上述 baseline-failing block 用例 (5/5 修复前 exit 0)。

## [1.66.2] - 2026-08-19

### Fixed — 两件 #128 转出修复 (aria-plugin #147 / #145)

**#147 UnicodeDecodeError 类级修复**: `issubclass(UnicodeDecodeError, OSError) == False` (ValueError 族) — `text=True` 调用点的 `(OSError, TimeoutExpired)` 形状 except 元组接不住解码异常。修类不修实例: 11 个生产调用点 / 8 文件统一加 `errors="replace"` (解码永不抛; U+FFFD JSON-safe, 无 surrogateescape 出口净化负担; canonical 先例 `coordination_ref.py` #61), 新增 repo-wide AST 守卫 `tests/test_subprocess_decode_guard.py` (生产面每个 `text=True` 调用点必须 `errors=` kwarg 或 ValueError 族 except; 修复前 RED 恰 11 点位)。普查勘正: issue 初筛的 `coordination_ref.py:255` 是假阳性 (已带 `errors="replace"`), 判据须含 `errors=` 维度。

**#145 BLOCKED 回显值脱敏 (Rule #7)**: exit-2 stderr 被 harness 回喂 AI (chat-visible), 内联真值时拦截回显本身成泄漏面。`Command was:` (先于 v1.66.1 存在) 与 `Triggering segment:` (v1.66.1 新增) 两发射点**同改**, 经 `_sg_redact_echo` 结构保留脱敏: `key=value` (引号感知) 与 ≥20 字符 `[A-Za-z0-9+=_-]` 裸 token → `[REDACTED]`; 类不含 `/` 保路径诊断价值; 宁过度脱敏, 无 `=` 短位置参数为已知残余 (全解析属 #138)。SC-22 5 断言 baseline-failing; SC-21 无值 fixture 逐字节不变 (契约演进为脱敏后形态 exact match)。

**SC-13 恒红修类**: 总数随 zsh 在场与否变化, 单一钉死值在无 zsh 机恒红 (实测 541 vs 535 零信息)。头注释改双值 `546 cases (540 without zsh)`, 断言接受任一。secret-hygiene.md 三处计数已同步 (standards `c8ff650`)。

回归: secret-guard 540/540 (本机无 zsh) + guard 3/3 + issue-triage 115 + phase-c-integrator 119 + state-scanner 1312 全绿 (`test_collision`/`test_coordination_ref_lib` 收集错误 = #134 在案, master 基线同在)。rule6_note: 纯 .py/hook 运行时变更, 零 SKILL.md 指令面/description 变更 → AB 不适用; substitute = 上述两组 baseline-failing 结构化测试。

## [1.66.1] - 2026-08-16

### Changed — aria-plugin #128 secret-guard 逐段 fail-safe 判定

复合命令 (`a; b` / `a && b` / `a || b`) 从整条判定改为**逐段独立判定**, 根治 Aria#170 段间 credit 残留 (前段的 `>/dev/null` 豁免漏给后段真泄漏)。实现: `safe_to_split()` 块结构 fail-safe 降级 + `split_top()` 引号感知切顶层 `;`/`&&`/`||` + `_sg_line_match()` 逐行 helper 复刻 grep 记录语义使 13 处 credit 判据零 fork + 判定循环先 pattern 后 credit 且**每段重置 has_filter** + 子 shell 隔离 fail-closed。541 回归全绿; 五档性能 min-based 均 ≤50% (最坏档 +12~34%)。

> **版本顺延**: 起草基线 1.65.5, ship 时并发轨已 ship v1.66.0 (#137 main 分支存在性核验), 故 1.65.6 顺延重算为 **1.66.1** (TASK-023 re-check SOT 机制)。

**两类行为变更 (发版须知)**:

**第 1 类 — 收紧 (`0 → 2`)**: 可安全分段的复合命令中, 单段命中危险 pattern 且该段无 value-redacting filter 时现在会拦 (以前整条的 filter 会遮蔽后段)。**迁移写法 (逐段补 redirect)**:
- `cat /opt/.env; echo hi >/dev/null` → `cat /opt/.env >/dev/null; echo hi >/dev/null` (或对读 .env 段加 `| jq keys` / `| sha256sum` 等 redacting filter, 或 `# guard:ack: <理由>`)
- `nomad var put p1 @f1 >/dev/null; nomad var put p2 @f2` → 每段各补 redirect: `nomad var put p1 @f1 >/dev/null; nomad var put p2 @f2 >/dev/null`

**第 2 类 — 跨段放宽 (`2 → 0`, 唯一 fail-open 方向)**: 依赖**跨** `;`/`&&`/`||` 上下文才能匹配的 pattern 逐段化后失配 → 今天拦得住的命令改后放行。工作面 = 82 条可跨段 pattern / 56 个可跨段家族, 实测 51 族 `2→0` (5 族结构性反例仍拦; printf 族因唯一 pattern 要求块字符→必降级, 天然不可跨段, 豁免)。**不需迁移写法** (是防护缩了, 发布须知); 根治见 [aria-plugin#128](https://forgejo.10cg.pub/10CG/aria-plugin/issues/128) 转出 1 (需完整 shell 语法解析, 另 spec)。含块结构 (`{ }`/`for…done`/`$()`/反引号/heredoc) 的命令维持现状 (fail-safe 降级为整条判定), 非本版引入。

## [1.66.0] - 2026-08-16

### Fixed

- **`phase-c-integrator`: main 分支存在性核验 — 关掉 Rule #8 那条恒真的腿** (aria-plugin #137)
  - 症状: 后端**结构上无法区分**「分支不存在」与「分支没有 in-flight run」—— 两者都返
    `InFlightStatus(runs=[])` ⇒ 判 `green`。而 `--main-branch` 缺省 `main` 而本项目主干是
    `master` ⇒ **这条腿恒真, 等于不存在**。
  - 实证: `--main-branch main` 由恒 `green` 变 `fail` + `kind=main-branch-not-found`;
    传 `master` 仍 `green` (正常路径不受影响)。
  - **两份实现都已加固**: `gate_check()` 新增核验步 (§C.2.4 步骤 2.2); SKILL.md 散文流程里
    两处写死的 `--branch main` 换成 `<MAIN_BRANCH>` 占位符 + 就地写明取值来源。
  - ⚠️ 判据是**解析出的 ref 名列表上的精确字符串比对**: ⛔ 不读退出码 (零命中亦返 rc=0) ·
    ⛔ 不用 `--exit-code` (无命中返 rc=2, 会被误分类) · ⛔ 不用 glob (`mast*` 会命中 `master`)。

### Added

- **`gate_check(..., remote: str = "origin")`** —— 带默认值, 25 处既有调用零改动; `main()` 新增
  `--remote` **并接线**。
- **`gate_error`** additive 可选输出键 (`{kind, message}`) —— `raw_message` 仍是主通道, 同文双写。
- **`skills/phase-c-integrator/references/pre-merge-gate-empirical-traps.md`** —— 半页, 7 条实测坑
  (改这段代码前先读)。九轮审计 2838 行规格里真正救过命的就是这些。

### Testing

- **111 → 119 passed**, 零回归。8 条新用例走**真实 `ls-remote` + 受控裸仓** (⛔ 不打桩核验入口)。
- **红窗**: 8 条在修复前全红。**拒绝能力对抗验证**: 坏实现「读退出码」被 4 条拒、「子串宽松匹配」被 2 条拒。
- 测试隔离照抄 #122 先例, 在 `_ProbeCacheResetMixin` **一处**统一打桩 (单次 `ls-remote` 实测 **8.7 秒** × 28 处测试)。

### Rule #6

照跑 AB, **不申请任何豁免**。通过率 **10/10 (100%) vs 基线 6/10 (60%), +40pp**。
⚠️ 既有两套件覆盖不到 §C.2.4 (在案 issue #127) ⇒ 按判据表第三行补建定向 fixture (旧版 1/4 / 新版 4/4)。
结果: `aria-plugin-benchmarks/ab-results/2026-08-16-v1.66.0-137-rule6/`。

⚠️ **本次不构成 #137 闭环的全部**: 散文流程与 helper 仍是两份实现 (只是都对了); 彻底收敛是后续可选项。

## [1.65.5] - 2026-08-02

### Fixed — 陈旧计数同步 (v1.65.4 收尾, 零行为变更)

- `hooks/tests/secret-guard.test.sh` 头部注释的 `Coverage: ~50 cases` 同步为实况
  **366**, 并加一句「保持同步」的提醒。该陈旧数字**已经误导过一次**: #170 cycle 的
  post_spec R1 据它把测试基线记成 ~50 (实为 347), 审计方实跑才发现。
- 同批 co-land: standards `secret-hygiene.md` 三处同类陈旧计数 (208 / 251 ×2 → 366)。

## [1.65.4] - 2026-08-02

### Fixed — secret-guard 补 `nomad var put` 拦截 (Aria #170 第 3 环)

`nomad var put` 在 **stdout 非 TTY 时** (Claude Code Bash 工具恒真) `-out` 默认切
`json`, 渲染**含解密 `Items` 的完整变量**到 stdout; 而 `risky_patterns` 只列
`nomad var (get|list)`, `put` **零覆盖** —— 这是 #170 中 T4 凭据 (`aria-build-bot-2026-Q3`)
泄漏的第 3 环真实机制 (issue 原文归因为「回显走 stderr」, 经核实不符: stderr 是
`-verbose` 档)。

- **新增 pattern** `nomad[[:space:]]+var[[:space:]]+put([[:space:]]|$)` — 尾边界
  必带 (无边界会误配 `nomad var putty`)。命中后走**既有** `has_filter` 闸门,
  **零新增豁免机制**: `>/dev/null` / `&>/dev/null` 等既有 credit 继续放行安全形态;
  `-out=none` 单独出现**不**豁免 (保守选择, 出路是补 redirect)。
- **测试 347 → 366** (+19): 7 条 baseline-failing (未加 pattern 时必 FAIL) + 12 条
  回归锁。含 `KNOWN-LIMIT` 用例锁定复合命令 credit 泄漏现状 (`a >/dev/null; b` 中
  第二段零保护 —— 该用例转红即提示架构面已收口), 以及正/负锚点锁定 SOT 推荐的
  `-out=json | jq '.Items | keys'` 放行而 `keys[]` 变体被拦。
- **覆盖率上限 (诚实声明)**: 新 pattern 仅对**单命令**有效。hook 的全部判定都是
  整命令字符串扫描, 复合命令中任一段携带 redirect 即令全段获 credit —— 含「一次写
  多个 var」的日常形态。故本次是**部分覆盖**, 非「`put` 已受保护」。
- **不做 issue 要求 2** (`/v1/var/` 读写分离): 经 Nomad 官方 API 文档核实, `PUT
  /v1/var/` 的成功 response body **含解密 `Items`** ⇒ 无 redirect 的写向 PUT 确实
  回显, 现行拦截**正确**, 该要求前提证伪, 零代码改动。
- Spec `secret-guard-nomad-var-put-echo` (post_spec **R1→R4**; R2 后 owner 裁定缩至
  最小范围, 架构面/stderr 假阴家族/`guard:ack` 文案实现不符/既有 pattern 尾边界与
  FP 面/per-pattern 条件提示 共 6 项转出独立 issue)。
- **co-land**: standards `secret-hygiene.md` v1.1.0→**v1.1.1** —— 4 个推荐位教用的
- **并发说明**: v1.65.2/v1.65.3 由并发 track 占用 (#124/#125/#126 path_coverage 修复), 本轨版本顺延至 1.65.4; 两轨改动面零重叠 (hooks vs phase-c-integrator)。
  `nomad var get -out=keys` 经实机核验为**非法 flag 值** (三个子命令的合法枚举均无
  `keys`), 且原写法 `… 2>/dev/null` 即便 flag 合法也会被本 hook 拦 (只挡 stderr)。
  已订正为 `-out=json` 经 jq 投影, 并补两段警示 (含 `2>&1 >/dev/null` 顺序陷阱)。

## [1.65.3] - 2026-08-02

### Fixed

- **同缩进块序列的 `paths:` 解析不出 (aria-plugin #125)** — YAML 允许块序列项与父键**同缩进**
  (PyYAML 实测合法)。`_extract_paths` 原用 `_indent_of(nraw) <= base_ind: break` 判出块
  ⇒ `items` 空 ⇒ `uncertain` ⇒ 该 workflow 恒 `covered` ⇒ **#122 的 not_applicable 机制对这类
  仓完全未生效, 恒 wait 原样存在**。修法: 序列项归属判据改 `>= base_ind`; **非序列项仍
  `> base_ind`** —— 同缩进的兄弟键 (如 `types:`) 必须终止值域, 该边界由 SC 负控钉死;
  空行与纯注释行不终止值域。本仓 4 份语料全用缩进 6 序列项, 此前零代价, 对采用者非零。
- **内部异常冒用 `git-diff-failed` (aria-plugin #126)** — 全捕获兜底原写
  `f"git-diff-failed: internal error {exc!r}"`。该 reason 在判定规则里有确切语义 (规则 1:
  git diff 失败 / main ref 缺失 / shallow 缺 merge-base) ⇒ 排查者去查 git 与 main ref, 而真
  bug 在 parser 里; 内部 bug 通常确定性触发 ⇒ **每次都稳定地指向错误方向**。修法: reason
  自成一档 `internal-error: <类型>: <摘要>`, 终态封闭集 **8 → 9**; docstring 契约与
  SKILL.md §C.2.4 的 D9 surface 枚举同步。gate 行为不变 (`unknown` ⇒ 退回现状), 变的是可辨性。
  附带: 「永不 raise」承诺此前**零测试覆盖**, 本版补上红窗。

### Testing

TDD RED→GREEN 8 条新测试, **3 条实测为红**; 另 5 条为负控与回归 (同缩进命中须 covered /
更深缩进行为不变 / 空行注释不断块 / 真 git 失败仍报 git-diff-failed / 永不 raise)。
phase-c 103 → **111**, 跨 skill `run_all_tests.sh` 9 OK / 0 FAIL (**1698 tests**),
独立复现脚本 (主仓 `.aria/repro/`) **3/3 → 0/3**。

### Rule #6

本版**动了 SKILL.md** (D9 surface 的 reason 枚举 + 措辞指引) ⇒ 处方性 · 运行时指令面, 与
v1.65.2 的纯脚本改动不同。但既有两个 AB 执行面**结构上覆盖不到**该行为 (parent 套件 3 个
LLM eval 与 C.2.4 无关; pre-merge-gate 套件 6 fixture 无一碰到 `path_coverage.decision ==
unknown` 分支) ⇒ 落判据表**第三行「套件覆盖外」**, 三条义务全做: 点名行为 + 新增定向 fixture
`NEG-3-internal-error-surface` (套件升 **1.1.0**, 首个碰到 unknown 分支的 fixture) + 套件
缺口 issue **#127**。

## [1.65.2] - 2026-08-02

### Fixed

- **C.2.4 gate 对非 ASCII 变更路径误放行 (fail-OPEN, aria-plugin #124)** — `path_coverage.py`
  的 `git diff --name-only --no-renames` 缺 `-z`, `core.quotePath` (git 默认 true) 把非 ASCII
  路径八进制转义并加双引号 (`"skills/\346\265\213/x.py"`), 该形态与任何 glob 恒不匹配
  ⇒ 变更被静默判为「不命中任何 paths」⇒ 假 `not_applicable` ⇒ **闸门在 CI 本该拦它时放行**。
  同一 workflow 同一条 `paths`, ASCII 路径判 `covered` 而非 ASCII 判 `not_applicable`。
  三处修法: (1) `git diff` 加 `-z` (对 quotePath 两种取值都正确, 评估不再依赖其值);
  (2) 解析改 `split("\0")` 后滤空串 — 一步同时处置尾随 NUL 与空 diff 的 `[""]`, 空 diff 仍
  正确落规则 2 `empty-diff`; 路径**不再 strip** (前后空白是文件名的合法部分);
  (3) `_run_git` 改 bytes + `decode("utf-8", errors="surrogateescape")` — git 不保证路径是
  合法 UTF-8, 原 `text=True` 严格解码会抛 `UnicodeDecodeError`, 与本模块「永不 raise」承诺
  冲突且会被上层兜底翻译成误导性的 `git-diff-failed`。
  TDD RED→GREEN: 新增 6 测试 (主用例修复前实测红; 红窗必要条件 = 非 ASCII 路径为变更集
  **唯一**命中项, 否则缺 `-z` 的实现靠同批 ASCII 命中项照样绿)。phase-c 97→103, 跨 skill
  `run_all_tests.sh` 9 OK / 0 FAIL (1690 tests), 独立复现脚本命中数 3/3 → 2/3。
  **Rule #6**: 零 SKILL.md / 零 description 变更, 内容属判据表第一行「命令」勘正
  ⇒ substitute SC 级 baseline-failing 结构化测试 (依据判据本体; 与 v1.64.1 #118/#119 纯脚本
  修复无 AB 归档的先例一致)。

### Known issues (v1.65.0 引入, 本版未修)

- **#125** 同缩进块序列的 `paths:` 解析不出 (`_extract_paths` 用 `<= base_ind` 判出块) ⇒ 该类仓
  #122 的 not_applicable 机制完全未生效, 恒 wait 原样存在。本仓 4 份语料全用缩进 6 序列项, 今天零代价。
- **#126** 全捕获兜底把评估器内部异常上报为 `git-diff-failed` ⇒ 误导排查方向; 且「永不 raise」
  承诺目前零测试覆盖。
- 复现: `python3 .aria/repro/repro-aria-plugin-124-125-126.py aria/skills/phase-c-integrator/scripts/path_coverage.py` (主仓)

## [1.65.1] - 2026-08-01

### Fixed — session-closer handoff_autofill yaml-only spec 静默假绿 (aria-plugin #121)

`grep_unchecked_tasks` 只扫 `tasks.md`, yaml-only spec (task-planner path B) 在 §2
carry-forward 汇编报 0 未完成 — #113 同根因跨 skill 第四处消费方 (由 session-closer
自身机械补漏机制在 #113 收尾时抓到)。

- **yaml fallback 分支**: tasks.md 缺席时经 #113 parser SOT
  (`state-scanner/scripts/lib/detailed_tasks.py`) 取残留; 并存时 yaml 不看 (镜像
  #113 决策 6, 防陈旧 A.3 期 yaml 双计)。fail-CLOSED 残留判据 = 非 done-family
  (`is_done_status` SOT 白名单) 全计入。
- **SOT 加载 = importlib 文件直载** (`_load_detailed_tasks_api`, 唯一模块名
  `aria_sc_detailed_tasks`): 零 sys.path 变更 — 规避 state-scanner 双 `lib` 包
  顶层名绑定顺序风险 (post_spec R2 证 sys.path 方案有 collectors/__init__ 链残余
  顺序隐患后改裁)。
- **不可用三形态统一 sentinel** (`sot_load_failed` / `read_failed` /
  `parse_failed`): source 带 `:unavailable` 机器判别后缀, item 模板
  `(unavailable: {kind} — {reason}) 需人工核对` — 任何不可用形态都不静默回 0
  (与病根同类的降级假绿被结构性堵死)。
- **yaml 存在性 = open-attempt 语义** (无 `isfile()` 前置闸门): 目录/权限错等
  「在场但不可读」→ sentinel; `FileNotFoundError`/断链 symlink → 缺席。
  `errors="replace"` 防 `UnicodeDecodeError` 逃出 OSError 闭包。
- 已知盲区 (spec 范围决策): Level 2 任务内联 proposal.md 的第三形态仍不可见 —
  follow-up issue 另开。
- Spec `session-closer-autofill-yaml-datasource` (post_spec R1→R3 CONVERGED:
  R1 4 REVISE 1C+6M → R2 1 REVISE 1M → R3 5/5 PASS; 报告 15 份)。测试
  SC-1~SC-9 (SC-1/SC-7 baseline-failing 已验 FAIL→PASS), session-closer 41→50,
  state-scanner 1322 回归绿, 真数据 dogfood 零噪音。Rule #6: deterministic
  script 变更 → SC 级结构化测试 substitute (rule6_note 见 spec)。

## [1.65.0] - 2026-07-31

### Added — C.2.4 路径覆盖感知 `not_applicable` 态 (aria-plugin #122)

根治路径过滤型 CI 仓库的 pre-merge gate 结构性恒 `wait` (v1.54.0 起累计 5 次人工
裁决绕行的终结; owner 2026-07-25 定案「唯一真机制」)。

- **新增 `scripts/path_coverage.py`** (stdlib-only 评估器): 仓根三目录
  (`.forgejo`/`.gitea`/`.github`) workflow 发现; `on:` 触发子集解析 (标量 / flow
  列表 / 块映射三形, push 与 pull_request 逐触发 OR 判定); 判定规则 1-8 全分割
  (数据依赖执行序, 互斥+全覆盖), reason 7 值封闭集全部可断言。
- **fail-toward-covered 骨架**: 一切不确定 → 行为退回现状 — YAML 解析失败 / git
  diff 失败 → `unknown`; 未建模 glob 语法 (`[abc]`/`!` 等) 判匹配; 零贡献触发键
  仅精确白名单 `{workflow_dispatch, schedule}` (`pull_request_target` 等未建模键
  按 covered); `paths-ignore` 按 covered; **workflow 文件自身变更强制 covered**
  (对 CI 配置动刀的 PR 永不 not_applicable)。`--no-renames` 使 rename 新旧路径
  都参与匹配; `git rev-parse --show-toplevel` 定仓根 (执行上下文契约成文)。
- **gate 集成** (`pre_merge_gate.py`): 评估点 precheck 后、(a) PR CI 查询前;
  `not_applicable` 跳过 (a) 不跳 (b) main in-flight (SilkNode PR-321 保护保留,
  stub backend NIE 经 (b) 照常 propagate); `compute_verdict` 显式分支 — in-flight
  空 → `green` + raw_message 警告留痕 / 非空 → `wait` (仅 (b) 轴); `path_coverage`
  additive 键仅最终 verdict 路径携带, 各早退分支六键不变。
- **config**: `path_coverage_enabled` 默认 `true` (owner sign-off 2026-07-27
  单独批默认项); false → 行为与 v1.64.x 逐字段一致。
- **文档**: SKILL.md §C.2.4 八处同步 (新步骤 2.5 + AI surface 双义务:
  not_applicable 警告行 + unknown 评估失败上报 — 评估器自身失效不得静默) +
  config-loader 登记 + workflow-state-schema `raw_message` 用途补注。
- **质量轨迹**: Spec post_spec R1→R4 CONVERGED (R1 5-agent 5/5 REVISE 含 4
  Critical [执行上下文 / glob 未建模方向 / 仓边界 / workflow 自身变更反向假绿],
  R2 新增 pull_request_target Critical, R4 PASS 0/0/0; 审计报告 12 份)。测试
  62→97 (SC-1~28; 既有测试 mixin 统一打桩评估器入口, 零真实 git 子进程卫生断言);
  全量跨 skill 1546 绿。Rule #6 照跑 AB (3 eval × with/old/without 三臂, 产出
  形态 descriptive 统一): new-vs-old 零回归 + 定向语义正向在场; without 臂真
  污染零命中 (DEC-20260722-001 决策 4 重测门 → 备选 [C] 关闭, #116 随之闭环)。
- **meta-dogfood**: 本 cycle 自身的 C.2 合并即 not_applicable **首个生产判定**
  (aether backend 真在场, (b) 轴真查, verdict=green + 双留痕) — 机制对自己的
  ship 给出了 spec 预测的判定。

## [1.64.1] - 2026-07-26

### Fixed — 跨 skill runner 生态两小缺陷 (aria-plugin #118 + #119, 打包 Level 1 cycle)

- **#118 tdd-enforcer 教学示例 pytest 收集失败**: `examples/python` 的 `src/` 不在
  path 且无任何 pytest path 配置, 按 README 跑 `pytest tests/test_calculator.py -v`
  或 cd tests 后裸 `pytest` 收集即 `ModuleNotFoundError: No module named 'calculator'`。
  在装了 pytest 的环境, 这使跨 skill 入口 `run_all_tests.sh` 恒 exit 1 (恒红侵蚀 runner
  信号; 无 pytest 环境则被 SKIP 掩住 — "exit 0 绿在缺依赖上")。修: 新增
  `tests/conftest.py` 把 `../src` 挂上 `sys.path`; 放 tests/ 同目录不受
  rootdir/confcutdir 影响, 两种调用形态 (README 形 / runner 形) 验证均
  `14 passed, 1 skipped`。
- **#119 run_all_tests.sh 详情抽取恒空**: 原 `grep -E '^(FAIL|ERROR):'` 只匹配
  unittest 失败行 (冒号紧跟), pytest 的 `FAILED <nodeid>` / `ERROR <file>` (空格无冒号)
  结构性零命中 — pytest 套件 FAIL 时「见下方详情」承诺落空, 须手动 cd 复跑才能定位。
  修: pattern 扩到两族并纳入 pytest `E   <原因>` 行 (光有文件名不够定位); 零命中时回显
  输出尾部 10 行兜底 (框架无关, 详情永不落空); 头注释点明「exit 0 是环境依赖的绿」
  (issue 附带观察成文)。
- **端到端验证**: 装 pytest 环境 (隔离 venv) 9 OK / 0 FAIL / 0 SKIP (1640 tests) exit 0;
  无 pytest 宿主 7 OK / 2 SKIP 形态不变。#119 修复用 #118 未修态作真实 FAIL 载荷验证
  (详情行打出 `E   ModuleNotFoundError` + `ERROR test_calculator.py`)。
- **Rule #6**: deterministic substitute — 零 SKILL.md 变更, 全部落确定性代码层
  (examples fixture + bash runner); 结构化验证 = 上述双环境端到端。
- triage 留痕: 两 issue `confirmed` (repro 4/4 + 3/3), comment 16938 / 16941。

## [1.64.0] - 2026-07-22

### Changed — `gate_result` 完整支持 `detailed-tasks.yaml` 数据源 (aria-plugin #113)

v1.61.0 为 yaml-only spec 加的是 **blanket unverified 兜底** —— 对「真干净」与「有 10 项
未完成」输出无差别, 归档门只能给一句笼统 warn。本版改为解析 `detailed-tasks.yaml` 后给出
**精确 per-spec 裁决**。

- **新增 `lib/detailed_tasks.py`** (parser 单一 SOT): 物理归位 `_TASK_ID_LINE_RE` +
  `_split_task_blocks` (承 `carry_forward.py` #134 先例, `spec_complete` re-import 不双写
  `- id:` 边界知识); range-bounded (`tasks:` 至下一 0 缩进顶层键) + indent-anchored 计数自洽;
  **字段列锚定**的 status/title 提取 —— `^[ \t]*status:` 会被折叠标量行 / 嵌套子映射的
  `status: done` 遮蔽任务真实 status (两形状均复现误判), 改为锚到任务自身字段列, 浅于/缺失
  即计残留 (fail-CLOSED); 白名单仅 `{done, completed}`; 承接 quote-aware
  `_strip_inline_comment` (原属 `custom_checks`, 循环导入所迫, 见 proposal amendment A-1)。
- **`gate_result` yaml-only 三态化**: 有残留 → `deferred_items` 精确列举 (status 残留 ∪
  行内标注两半, 镜像 `tasks.md` 路径) / 真干净 ∧ 零 done-family 集成 title → **full pass**
  (不 warn 不建 tracker) / parse 失败 → 退回诚实 blanket (`-unparseable`)。属实性轴 scoped
  披露 (`-integration-claims-unverified`), 不静默降格 pass 语义。
- **probe fold 可达性窄化**: yaml-present 臂 fall-through 到 `_fold_runtime_probe_declaration`
  —— **有意反转 DEC-20260705-001 §What Changes ③ R3 于该子类**。原裁决前提是「spec 结构性
  不完整 ⇒ 探针无意义」; 精确解析使该前提失效, 若续早退, 一个声明了探针的 yaml-only spec 可
  干净 `pass` 而探针从未跑过 = 新的假绿角落。proposal-only 与 tasks.md-unreadable 两臂**维持**
  v1.54.0 designed 早退 (由未触碰的守卫测试锁定)。
- **`is_spec_complete` yaml tasks-branch** (OR 中支) + **collector `carry_forward` yaml
  fallback** (yaml-only spec 此前恒 0 展示假绿)。

### Fixed — pre-merge review 处置

- 🔴 **CRITICAL (fix-introduced)**: 新解析的崩溃兜底写成 `except: soft_errors.append(...)`
  而 `verdict` 保持 `pass` —— 唯一完成度数据源崩溃时 gate 反报干净 pass, **正是本 change
  立意要消灭的 #166 病在自己的兜底路径复发**。同文件姊妹处理器 (probe crash) 写对了,
  **同文件内不一致本身即信号**。改 fail-toward-warn。
- 「有记录」≠「有路由」: `soft_errors` 看似已 surface, 但 `openspec-archive` 只按 `verdict`
  路由、只按 `d_payload != null` 建 tracker, 无人读 `soft_errors` ⇒ 等价静默。
- code-reviewer 4 Important 中 3 条同型: **测试声称了它没验证的东西** (目录当不可读文件被
  `.is_file()` 先挡 / 同名测试测的是反面 / 断言全包在无保护 `if` 里)。

### Added — Rule #6 决策表第三行的定向替代 (非简单豁免)

`references/runtime-probe-declaration.md` 是**处方性 authoring 向导** (spec 作者读它判断
自己写的 `runtime_probe:` 声明会不会被归档门评估)。按 owner 2026-07-20 第三次收敛的判据
(`standards/conventions/skill-benchmark-exemption.md`, 判据 = 内容是否影响 AI 行为 + AB
测不测得到) 落**第三行**: AB 套件结构上测不到 authoring 行为 (11 个 state-scanner eval 全
是 scanning 场景; 全套件 `grep -rl runtime_probe` **零命中**) ⇒ 跑 AB 是测量剧场。按 §3
三条落地, 缺一回落照跑:

1. **点名行为** + 为何套件测不到 (实测证据非断言);
2. **新建定向可证伪 fixture** `tests/test_runtime_probe_authoring_guide_contract.py` —— 验
   「向导承诺 ↔ 运行时现实」逐行一致。**双路径证伪实证**: (A) 回退向导改动 → 4/4 红;
   (B) 保留表格但把 yaml-only 行 ✅ 篡改为 ❌ → **精确只红对应那一条**, 另 3 条保持绿;
3. **套件缺口开成 issue** aria-plugin #117 (「AB 缺 authoring 维度」, 与 #116 正交)。

测试 1250 → **1322 全绿**。版本让位第 5 次 (v1.63.0 被并发轨占用)。
SKILL/Agents 数不变 (35 user-facing + 7 internal = 42, 11 Agents)。

## [1.63.0] - 2026-07-20

### Added — `host-docker-logout-guard` PreToolUse hook (Aether #234 预防层)

heavy 宿主 `/root/.docker/config.json` 的 login 态是**节点常驻 T2 registry 凭据**
(act_runner 拉 runner-images / aether-build 拉 base image 都经它), 不归发起 ssh 的
session 所有。2026-07-08 (heavy-3) 与 2026-07-16 (heavy-1) 两起 wipe 均为 AI session
ssh 进宿主跑完 build/release 后"礼貌"执行 `docker logout` 所致 —— 留下 16B
`{"auths":{}}`, 下一次冷缓存 CI build 报 unauthorized; 两次都因 auditd 缺席 +
journald 已轮转而需要事后取证才定位。

- **拦截条件 (四者同时成立才 exit 2)**: 命令含 `docker logout` + 含 ssh/scp 指向
  heavy (heavy-1..5 或 192.168.69.80-84) + 未设 `DOCKER_CONFIG` + 无 `# guard:ack:`。
- **阻断消息给出路**: 多数场景无需任何 login/logout (宿主已持该凭据); 需要不同凭据
  走 `DOCKER_CONFIG=/tmp/iso` 隔离; 凭据真丢了是**从健康节点复制修复**而非 logout。
- **误报防线**: ssh/scp 向量为必要条件, 故纯文档字样 (commit message / md / grep)
  不触发 —— 针对 secret-guard 已连踩两次的 doc-words 误报形态设了 6 条 ALLOW 对照。
- **已知边界 (写在文件头, 不粉饰)**: 若 logout 与 ssh 落在**不同 tool call** 则不拦
  (两起已知事件恰为单次调用); 非宿主侧控制 (`nomad alloc exec` / 可写挂载仍可 wipe);
  `DOCKER_CONFIG` 采全命令粗判。持久防御仍是 auditd watch (10cg.local#19) 与
  act_runner `valid_volumes` 收窄。
- jq 缺失时**告警放行**而非 fail-closed —— 不新增第二条会话死锁路径 (#154 教训),
  jq 硬依赖由 secret-guard 单独把关。
- TDD 三段: RED (仅测试, 18/18 fail) → GREEN → 测试加固 (补 2 条注册断言, 两态
  验证非空洞)。BLOCK 用例是 session transcript 复原的两起事件**逐字命令形态**;
  BLOCK/ALLOW 双向并存使恒定返回的桩无法通过。
- 注册**并入既有 Bash matcher 的 hooks 数组**, 不新增第二个 `matcher: "Bash"` 条目
  (后者会让 secret-guard 的 `.hooks[0]` 注册断言改测新 hook, 静默架空既有覆盖 ——
  实现中真踩到过, 故补断言锁 secret-guard 的首位)。

## [1.62.2] - 2026-07-20

owner 裁决的两条收尾 (Aria #168 裁决 1 与裁决 3)。

### 移除

- **`state_scanner.sync_check.warn_after_hours` 配置键彻底删除** (task 7.2 / F2′ 收尾)。该键在生产代码里**从未被读取过** —— 实查全仓 `.py` 零命中, `sync.py` 只读 `state_scanner.multi_remote.enabled`。而 `multi_remote.py` 的 docstring 三个版本以来一直声称它「remains in the config schema for `sync.py`'s own consumption」, 与 `sync-detection.md` 的 (正确的)「从未被任何代码路径消费」互相矛盾 —— post_planning 补审抓出该互斥, owner 裁定按事实删除。
  - 清扫点: `config-loader/DEFAULTS.json` / `config-loader/SKILL.md` / `.aria/config.template.json` (**采用者模板** —— 每个新接入项目此前都会拿到这个不生效的键) / 本仓 `.aria/config.json` / `sync-detection.md` 两处现行时描述。
  - **对采用者**: 无行为变更 (该键从未生效)。配置里仍留着它的项目不会报错, 只是彻底成为无人读取的文本。新鲜度判据一直是也仍是 `sync_status.multi_remote.*.remotes[].evidence_grade`。

### 新增

- **`skills/run_all_tests.sh` — 跨 skill 全量测试入口**。此前每个 skill 的 runner 只扫自己的 `tests/` (state-scanner 的 `run_tests.py` 把 `TESTS_DIR` 硬编码成自己的目录), 全仓仅它一个 runner ⇒「改了 A skill 里、消费方在 B skill 的代码, 只跑 A 的测试」是**结构性漏检**, v1.62.0 真的因此 ship 了一条红测试。
  - **设计要点 (区分「真失败」与「跑不了」)**: 本仓部分 skill 是 pytest 套件而 pytest 非本项目依赖 (stdlib-only 是 state-scanner 的硬约束)。把「没装 pytest」算成红会让这个入口默认就是红的 —— **而一个默认红的检查等于没有检查**, 会立刻被学会忽略, 正是本 spec 全程在打的恒红面。所以缺依赖记 SKIP 并写明原因, 只有真失败才 FAIL。
  - 实测: 7 OK / 0 FAIL / 2 SKIP, 累计 **1439** 个测试, 退出码 0。
  - **可证伪性已验**: 把 v1.62.0 那个真实缺陷 (session-closer 判据退回 `reachable`) 注入回去 ⇒ 该入口转红并点名 `session-closer`, 退出码 1。

## [1.62.1] - 2026-07-19

post_planning R2 抓出的**残留静默失败**修复 (patch; 非 v1.62.0 引入, 但同属本 spec 要根除的形态)。

### 修复

- **`parity=equal` + 陈旧证据在 handoff 里完全静默** (R2 I-1): `session-closer` 的 `fill_sync_section` 只对 `parity=="unknown"` 做 reason 分诊; 而 `evidence_grade=stale_unverified` 档**按设计保留 `parity="equal"`** (只有 `expired` 会被 `_apply_freshness_downgrade` 翻成 unknown), 于是整个从 unknown 分诊的门缝溜走 ⇒ **handoff 写着「origin=equal」零告警, 而同一份 snapshot 的 `overall_parity` 是 false**。两个人类可读产物互相矛盾 —— 正是本 spec 立项要根除的「陈旧 refs 上的 equal」在姊妹消费方复发。现补一档告警「该 equal 未经本轮验证, 不可当已同步」, 并配 fresh-equal 负控防其退化为噪音源。
- **benign-reason 集合导入失败的静默降级现可见** (R2 M-2): 跨 skill import 挂掉时原样返回空集 ⇒ 所有 `parity=unknown` 被保守升级为告警, 但**使用者看不出这是降级**, 只看到一堆无来由的告警。改为哨兵子类 (行为与空集逐字节一致, 身份可辨), 调用方在 warnings 里写明降级发生。

### 测试

+3 (`session-closer` 62 → 65): stale-equal 正控 / fresh-equal 负控 / `fetch_ok=not_attempted` carve-out (R2 M-1 指出该 carve-out 有五行注释论证却零测试锁定, 变异存活)。**双变异验证**: 删 I-1 分支 + 放宽 `fetch_ok` 判据 ⇒ 对应两条测试各自转红。

## [1.62.0] - 2026-07-19

主 spec `state-scanner-stale-refs-false-parity` **Phase 4 (29 TODO 实质收口)**。核心四段式已于 v1.60.0 ship, 本版收口余下实质 TODO, spec 随之具备归档条件。

### ⚠️ 行为变更 (采用者必读)

- **`enforced_remotes` / `read_only_remotes` 从惰性配置变为承重** (task 6.1/6.2/6.4)。此前这两个键**只**影响 gitlink R×S 循环与 F3′ fetch 范围, **不影响** `overall_parity` / `has_unreachable_remote` 的核心裁决 —— 即「配了等于没配」。现在它们直接决定裁决参与集:
  - 配了 `read_only_remotes` 的采用者: 该 remote 的 behind/diverged/不可达**不再**拉低 `overall_parity` (此前反而会, 因为 remote_refresh 早已跳过它的 fetch 而裁决仍向它索要新鲜证据 ⇒ 恒 false)。这是**修复**, 但确实改变了输出。
  - 配了 `enforced_remotes` 白名单的采用者: 白名单外的 remote 不再参与裁决。
  - **opt-out**: 不设这两个键 = 自动发现全部 remote = 与 v1.61.0 行为一致。
- **命名空间对齐** (task 1.6): skill 级 `state_scanner.multi_remote.{enforced,read_only}_remotes` 为 null 或**整块缺席**时, 继承顶层 `multi_remote.*` (phase-c-integrator §C.2.5 step 3 已发布契约)。此前 state-scanner 只读 skill 级, 与 phase-c-integrator 对「该强制哪些 remote」给出不同答案 = cross-skill split-brain。
- **`verify_mode` / `ls_remote` 路径退役** (task 1.10/OQ-F): 配置键现被**忽略** (不报错, 继续扫描)。F3′ 已让网络往返冗余; 保留它等于第三个独立可达性计算点。`remotes[].method` 恒为 `local_refs`; `remotes[].reachable` 恒为 `true` (真实信号见 `fetch_ok`/`evidence_grade`)。独立 skill `git-remote-helper` 的 ls_remote 模式**不受影响**。
- **git 非交互契约** (task 3.4): 所有 git 子进程加 `stdin=DEVNULL` + `GIT_TERMINAL_PROMPT=0` + `GIT_SSH_COMMAND` BatchMode/ConnectTimeout (仅当采用者未自设)。凭据/host-key 提示不再挂到超时。

### 新增

- **AC-5 跨 collector 自洽检测** (task 2.12) — ⚠️ **advisory 级, 非裁决级**: `tracks_multibranch` 与 `sync_status` 互相矛盾时 (同分支 handoff track 对 HEAD 不可达 ∧ snapshot 仍宣称 parity 健康) 记 `snapshot_self_contradiction` 到 `errors[]`; 无法评估时记 `snapshot_consistency_inconclusive` (不静默)。检测集 = 裁决集 (`enforced_remotes_resolved`), 不硬编码 origin。
  **限定 (post_planning 补审 C-1)**: 本实现**只检测并上报, 不改变裁决** —— 它不会把 `overall_parity` 翻成 false, 也不会写 `reason`。AC-5 原文要求的是裁决级断言 (「不可达 ⇒ overall_parity=false 或 reason 非空」), 该维度**未实现**。且 `errors[]` 目前不在 `output-formats.md` 的渲染清单里, 消费方需自行读 snapshot 的 `errors[]` 或依据 scan.py exit=10 感知。**不得据此认为 snapshot 已能自动拒绝自相矛盾的 parity 结论。** 补齐条件见 [Aria #168](https://forgejo.10cg.pub/10CG/Aria/issues/168)。
- **snapshot 新字段** (additive, 不 bump schema): `sync_status.multi_remote.enforced_remotes_resolved[]` / `excluded_read_only[]` —— 裁决基于子集, 子集必须可读, 否则过滤后的红没有理由。policy 排除全部 remote 时另发 `enforced_set_empty` soft error (裁决仍 fail-CLOSED false)。
- **`multi_remote_drift` 第七路** (task 13.3/9.2): gitlink 层成因接入 dispatch, 建议 `git -C <submodule> push <remote> <branch>`。与 remotes[] 层六路正交, 可同时命中。
- **OQ-C 裁定** (owner 2026-07-19, task 1.3/9.3): 不造有状态冷却; 无任何新鲜证据时 drift 规则降级为离线横幅。降级只在建议层, 裁决层照常 fail-CLOSED。

### 修复

- `session-closer/handoff_autofill.py`: `reachable is False` 随 ls_remote 退役成死码, handoff 静默不再报 remote 不可达 → 改读 `fetch_ok`。
- 运行时缓存 `.aria/cache/remote-refresh.json` 曾被误提交 (每次扫描脏工作树 + 随插件分发) → 移出索引 + `.gitignore`。

### 文档

task 1.8 (SOT 指针) / 3.2 (改名遗漏) / 7.2 (退役键 ≥8 处清扫) / 10.4 / 10.6 / 10.7 / 11.2 (AB rubric 按 v4+ unknown 二分语义精确化)。

### 质量

测试 1232 → 1250。双轮独立对抗 review (silent-failure-hunter + code-reviewer) 命中 2 Critical + 5 Important + 3 Minor, 全部修复 —— 其中 3 条属「勾选完成≠运行现实」(AC-5 探针 fail-OPEN 且被自己的测试锁死 / task 1.6 继承在最常见配置形态下未生效 / `reachable` 退役留下活消费方)。真实 dogfood 验证。

### 仍未做 (spec 内, 明示不冒充完成)

- task 3.16 k_eff `observed_rotation` 持久化: **DEFERRED** (fail-CLOSED, k_eff=k_min 冷启动)。AC-15 防饥饿仅对 rotation ≤ 3 的采用者完全成立。
- task 3.5d 永久失败 leg 退避 (`consecutive_failures` + 2^n 跳过): 未实现。
- ~~task 11.1 `/skill-creator` AB benchmark: 本 cycle 未重跑 (机械 collector 改动为主, 未改 SKILL.md description/指令面)。~~
  **[已更正 2026-07-20]** 该豁免理由**不成立** —— post_planning 补审 (M-E) 与 owner 复议均判定: 本 cycle 改了 `references/rules/basic-rules.md` 77 行 (新增 `multi_remote_drift` dispatch 第七路 + `degrade_when`), 那是「在什么状态下给什么建议」的**判定规则**, 属指令面。owner 裁决 2026-07-20: Rule #6 的 `deterministic substitute` 豁免机制先例收窄到 v1.59.0/v1.60.0 两个 phase, **Phase 4 不适用, 补跑 AB**。
  **AB 已补跑** (三臂 with_skill/old_skill/without_skill, 8 run, 结果 `aria-plugin-benchmarks/ab-results/2026-07-20-v1.62.0-phase4-rule6/`):
  - **正向证据 (窄但干净)**: `A11 离线降级` 三向完全区分 —— with_skill 三个 run 全部产出行为分支「无新鲜证据时不走 dispatch, 改降级横幅; 降级只在建议层, 裁决层照常 fail-CLOSED」, old_skill 与 baseline 零产出。
  - **核心靶未被捕获**: `A10/B4 gitlink 第七路` 的实质提升真实存在 (old_skill 自述「dispatch 表尚未新增第七路, AC-16 只是设计意图未接线」= (b) 档; with_skill 作为已接线 dispatch 给出 = (c) 档), 但原断言只要求「提及」⇒ 两档同分, 连 baseline 靠通用常识也满分。已把断言拆条 (ab-suite v1.5.0)。
  - **控制组零回归** (eval-06 两臂 4/4)。
  - ⚠️ **Rule #6 canonical 维度 (skill vs no-skill) 本次不可用**: `CLAUDE.md` 自动加载进每个 agent, 其项目状态段含 `evidence_grade`/`gitlink_integrity`/`fail-CLOSED`/`overall_parity`; eval-11 的 baseline 逐字用了 `stale_unverified`/`expired`/`fail-closed` 与该段同形 ⇒ 搬运而非模型自身知识。且两个 baseline 臂实跑只读 git 否证了场景前提, skill 臂按测试集范式作描述性推演, 三臂不在回答同一问题。**在本仓内做干净的 without_skill 臂结构上不可能** —— 未据此列下任何「skill 有价值」的结论。
  - **顺带修了测试集 4 处缺陷** (ab-suite v1.4.0→1.5.0), 最要命的是 `A5 写反`: 本场景 `overall_parity=true`, 1.35 的正确行为是**不触发** (ahead 被 clause 4 排除 + dispatch 表 `triggers_rule:false`), 按字面评分会把两个 skill 臂的正确推演判成错。该断言是 v9「六路分派」改动后没跟上的遗留。

## [1.61.0] - 2026-07-19

### Fixed
- **OpenSpec dimension silent false-green — 3 defects** (10CG/Aria #166; Spec `state-scanner-openspec-collector-false-green`, post_spec convergence R1→R4 CONVERGED). All three shared one failure mode: returning a clean-looking result instead of failing when they should.
  - **Defect 1 — `collectors/openspec.py`: `changes/` missing → silent all-zero, and `archive/` not scanned either.** The `changes_dir.is_dir()` early-return also skipped the (orthogonal) `archive/` scan, so a repo that archived its last spec — git then drops the now-empty `changes/` dir — reported `configured=false / 0 active / 0 archived` identically to a repo that never used OpenSpec. Observed false-green for ~8 weeks in a consumer project. Now: the early-return is gone (the changes loop no-ops via a guarded iterable), `archive/` is always scanned (`archive.total` reflects disk), and a `layout_drift` soft_error fires **only with evidence** of prior/misplaced use (non-empty `archive/`, or a stray `*proposal*.md` / non-`changes` subdir holding a `proposal.md`) — a genuine cold-start or non-OpenSpec repo stays silent. `configured` keeps its documented `openspec/changes/ exists` semantics (stays `false` on the drift path); the soft_error carries the disambiguation. New: `archive.total > 0` can now coexist with `configured=false`.
  - **Defect 2 — `lib/spec_complete.py`: archive safety net blind to `detailed-tasks.yaml`-only specs.** `gate_result()` early-returned at its own tasks.md-absent branch, so a spec using `detailed-tasks.yaml` (task-planner path B) archived with `verdict=pass` / `d_payload=None` / empty `unverified_claims` — residual deferred items buried with no tracker, headless included. Now that branch appends one `unverified_claims` entry (`{claim, reason, symbols}`), raises `verdict` to `warn`, and builds a non-`None` `d_payload`, so **both** existing #95 surfacing paths light up: Step 2 `warn_overlay` persists it to frontmatter and Step 7's D auto-issue (gated on `d_payload != null`, not on verdict) creates the tracker. Zero changes to `openspec-archive`. Follows the mainline `_fold_runtime_probe_declaration` warn/invalid double-write precedent. Full `detailed-tasks.yaml` parsing (precise per-spec verdict) is a deferred follow-up — until then every yaml-only spec warns, an honest "cannot verify" state rather than a false clean.
  - **Defect 3 — `collectors/_status.py`: `_normalize_status("Completed") → unknown`.** #101's word-boundary fix (`\bcomplete\b`, to stop `incomplete` shadowing `complete`) over-tightened and dropped the natural inflection into `unknown`, which further generated `design_deferred` noise. Added `completed` to the done-family tokens; `\bcompleted\b` does not match `uncompleted`/`incomplete`, so #101 stays closed.
- **`openspec_scan_failed` soft_error** (same batch, review-driven): an unreadable `openspec/` or `openspec/archive/` (permission/IO) now surfaces instead of being swallowed — a silently-empty result would have made an unreadable directory indistinguishable from a non-OpenSpec repo, i.e. a fresh instance of the very false-green this release removes. Caught by silent-failure-hunter as a fix-introduced regression in the first implementation (`except OSError: pass`) and corrected before merge.

### Documentation
- `references/state-snapshot-schema.md`: `layout_drift` + `openspec_scan_failed` kinds, and the new `configured=false ∧ archive.total>0` combination.
- `references/status-field-guide.md`: `completed` added to the done-family token table (+ #166/#101 note).
- `references/output-formats.md`: worked example for the layout-drift render path, so it is not mistaken for the "not configured" template.

### Testing
- 13 new tests across 3 files, each defect written baseline-failing first (RED verified) and including symmetric negative controls: cold-start must not fire `layout_drift`; a spec with both `tasks.md` and `detailed-tasks.yaml` must not fire the source-unsupported claim; `uncompleted`/`incomplete` must not normalize to `done`. Full suite 1232 tests green (rebased onto the v1.60.0 main-spec Phase 1-3 baseline); dogfood confirms `scan.py` exits 10 on a synthetic drift fixture with `archive.total` correct.
- Rule #6 benchmark N/A: mechanical collector fix, no SKILL.md description/instruction change for a with/without AB to measure.
- SKILL/Agents counts unchanged (35 user-facing + 7 internal = 42, 11 Agents).

> Version note: this change originally claimed v1.60.0; that number was taken by the concurrently-shipped main spec `state-scanner-stale-refs-false-parity` (Phase 1-3 core), so it yielded to v1.61.0 and rebased onto that baseline.

## [1.60.0] - 2026-07-19

### Changed / Fixed — main spec `state-scanner-stale-refs-false-parity` (false-parity core)

**⚠️ Behavior change (task 13.6): `sync_status.multi_remote.overall_parity` now reports `false` in the accident shape where it previously FALSELY reported `true`.** A submodule gitlink the parent repo published but which is unreachable on a remote (the 2026-07-12 R5-C-A accident: `standards@79b7cd6` orphaned on github) is now detected and blocks. `parity` semantics (incl. `ahead` staying non-blocking) are unchanged. `git fetch` in the new collector carries `--prune` (fossil remote-tracking refs no longer make reachability false-green).

Four-part fix — *freshness by fetch, not by measurement*:
- **F3′ `remote_refresh` collector (Phase 0.5)**: parallel per-host `git fetch --no-tags --prune`, deadline-bounded, over every enforced (repo, remote) leg (main + submodules). Legs cut by the deadline report `fetch_ok="not_attempted"` (not blocking). `coordination_fetch` is now a backward-compat shim derived from this collector's origin leg. New config keys `state_scanner.multi_remote.{refresh_deadline_seconds=15, per_host_fetch_limit=4, fetch_timeout_seconds=30}`.
- **F1′/F4′ dual-role predicates + `evidence_grade`** (D15′/D20): per-remote `evidence_grade ∈ {fresh, stale_unverified, expired}`. `overall_parity = enforced_set≠∅ ∧ (∃ r: parity==equal ∧ evidence_grade=="fresh") ∧ (∀ R: ¬gitlink_blocking) ∧ (∀ r: parity∉{behind,diverged} ∧ ¬blocking_unknown)`. A stale `equal` is no longer positive evidence (the founding 14h-stale bug); `_blocking_unknown` is the strict complement of `_benign_unknown` (fail-CLOSED, never a positive enum).
- **F10″ orphaned-gitlink reachability**: new `multi_remote.gitlink_integrity[]` per-(remote, submodule) `{status ∈ 9 values, consecutive_unverified}`. `orphaned` ⇒ blocking; BOTH `ok` and `orphaned` verdicts are gated on 豁免资格 freshness (a verdict off stale refs collapses to `orphan_unverified`, D18-escalated to blocking after `k_eff` scans).
- **F2′** retired the FETCH_HEAD-mtime `local_refs_stale` signal. **F9′**: `sync.py` now consumes the F1′/F3′ freshness (`evidence_grade` on `current_branch` + `submodules[].drift`) instead of re-measuring; the US-008 directional guard (`sync.py`) is byte-for-byte untouched.
- **9.7 offline freeze** (`ARIA_SCAN_OFFLINE` / `ARIA_SCAN_NOW` / `ARIA_SCAN_FETCH_BUDGET`) makes repeated scans byte-stable, eliminating `test_two_consecutive_runs_diff_zero` drift.

### Notes
- Delivered across four blueprint→implement→adversarial-review dynamic workflows + main-loop verification (a BLOCKER false-green in the gitlink `ok` path — an `ok` verdict computed off stale refs — was caught in review and fixed). Full state-scanner suite 1219 green + real-repo dogfood validated (gitlink_integrity 5 ok / 1 no_matching_remote honest, no false orphan). **Spec remains ACTIVE (not archived)**: 79/119 tasks done; k_eff `observed_rotation` DEFERRED (fail-CLOSED, k_eff=k_min cold-start); 29 tasks TODO — F5′ enforced/read_only-remote wiring into `_overall_parity` (6.1/6.2), non-interactive git hardening (3.4), tracks_multibranch same-branch unreachability (2.12, AC-5), config namespace alignment (1.6) — see `docs/handoff`. SKILL/Agents unchanged (35+7=42, 11 Agents).

## [1.59.1] - 2026-07-17

### Fixed
- **False `clock_skew_conflict` in Layer-L reconcile** (aria-plugin #111): `reconcile()` Rule 5.1 compared `claimed_at` across ALL candidates including stale historical claims. A stale claim's `claimed_at` reflects past work, not a concurrent clock reading, so pairing it against a fresh claim false-positived clock-skew on normal time spans (two 3-day-stale `yielded` claims 5h44m apart were read as a 20663s "clock skew", misdirecting diagnosis toward NTP). Skew is now computed only among **fresh (non-stale, heartbeat < STALE_TTL) candidates**; `< 2` fresh → skew undefined (`None`), never a conflict. Winner selection (Rule 5.2) is unchanged — a stale winner is still caught by Rule 6 stale-takeover.
  - `yielded` **remains an active candidate** (a voluntarily-paused session reconcilable back to ownership, `concurrent_tracks.py:30`); the fix is scoped to the skew calculation, not the candidate set. `worktree_manager`'s separate `_TERMINAL_STATUSES` (which preserves a yielded session's worktree) is deliberately unrelated and unchanged.
  - 3 new regression tests (stale-excluded / single-fresh-amid-stale #111 repro / genuine-fresh-pair-skew-still-detected guard); reconcile suite 58 pass, full state-scanner 1074 pass. code-review PASS (0 Critical / 0 Important).
- SKILL/Agents counts unchanged (35 user-facing + 7 internal = 42, 11 Agents).

## [1.59.0] - 2026-07-17

### Added
- **Main-spec Phase 0 (prereq)** for `state-scanner-stale-refs-false-parity` (v10, Approved): lands the zero-behavior-change foundations for the false-parity fix, shipped independently ahead of the Level-3 core (Phase 1+). No production code path changes yet.
  - **F5′ `resolve_enforced_remotes`** (`collectors/multi_remote.py`): pure function resolving the enforced-remote set, with the `enforced_remotes: []` → auto-discover-all-remotes trap guard. **INERT** — no call site until Phase 1 F4′.
  - **`sync_freshness.*` config keys** (`config-loader/DEFAULTS.json`): defaults for the forthcoming freshness window / generation logic.
  - **D16 predicate-domain-table skeleton** (`state-scanner/references/predicate-domain-table.md`): the mechanized predicate-domain sweep table that turns "同类修复" from discipline into mechanism.
  - 8 tests pin the foundations (`tests/test_mainspec_phase0.py`); full suite 1072 green. F5′ inertness confirmed (zero call sites) → Rule #6 benchmark N/A (no behavior change to AB-test).
- SKILL/Agents counts unchanged (35 user-facing + 7 internal = 42, 11 Agents).

## [1.58.0] - 2026-07-16

### Security (Rule #7)
- **Git-command stderr typed channel** (Spec B `state-scanner-snapshot-stderr-secret-leak`): git stderr can echo a credential URL (a failed `git fetch` prints the remote, whose userinfo may hold a token — Layer-2 aria-runner containers use exactly such URLs); `snapshot["errors"][].detail` is read into the AI conversation, so raw stderr must never reach it. `_common.py` adds `GitErrorClass(label, rc, cmd)` — a frozen dataclass with **no stderr field** — plus `classify_git_error(rc, stderr, cmd)` which consumes stderr into a bounded label (`{network, auth_403, non_ff, git_missing, other}`) and drops it. Once inside a `GitErrorClass` raw stderr is type-level incapable of surviving.
- All 5 direct passthrough callsites (git.py ×2, sync.py ×3) route through `classify_git_error`; the 4 stderr-baking helpers (handoff_multibranch ×3 — `_list_handoff_files` benign-skip preserved — / handoff_worktrees ×1) classify **internally** so stderr never crosses a function boundary. `coordination_fetch._classify_error` DELEGATES to the shared classifier (byte-identical wording, no third copy).
- Secondary leak capped: `_run`'s timeout/FileNotFound branches put the argv (fetch's credential URL) into the returned stderr — that string dies in the classifier.

### Added
- `§3b` signal-table expansion in `_map_git_error_signal`: network + `unable to access` / `failed to connect` / `couldn't connect` / `tls`; auth + `permission denied (publickey)` ONLY (R6-m1 guard: bare local-FS "permission denied" stays `other`, not mislabelled auth).
- `scripts/lint_stderr_typed_channel.py`: AC-2 best-effort AST lint tracking `_run`'s third return value (denylist: JoinedStr / soft_error / Return). **best-effort, not sound** (option B) — code-review is the authoritative completeness gate; single-level tracer, intermediate-var-transit gaps documented.

### Notes
- Delivered via two dynamic workflows (blueprint backend-architect+qa-engineer → core main-loop implementation → adversarial review code-reviewer+silent-failure-hunter); 1047 real-green + 1 AC-5-exempt flaky. Landing order C→B→main (C = v1.57.0 shipped); B precedes the main false-parity spec's F3′. SKILL/Agents unchanged (35+7=42, 11 Agents).

## [1.57.0] - 2026-07-16

### Added
- **`generated_at` snapshot 顶层字段** (Spec C `state-scanner-issue-cache-freshness-assertion`): scan.py `build_snapshot` 入口捕获 ISO 8601 UTC scan-start 时刻。Additive — `snapshot_schema_version` 仍 `"1.0"`。已在 `normalize_snapshot.TIMESTAMP_KEYS` 打码。
- **custom_checks `skip` 状态 + `skipped` 计数** (AC-5b): check 打印首个非空 stdout 行以 `##SKIP##` 开头 + exit 0 → status=`skip`（可见，计入 `skipped`，不计入 `failed`）。用 stdout marker 而非 exit 2（避免与 grep/diff/argparse 的错误码撞车，静默把真故障降级 skip）。
- **`issue_cache_freshness_probe.py`** 可复用探针（仿 `coordination_probe.py`）：`evaluate()` 纯函数可测。

### Changed
- **`issue-cache-freshness` check 重定义**: 从跨 scan 文件 mtime（Phase 1.11 早于 1.13 重写缓存 → 结构性恒红）改为 lag-1 读上一份 snapshot 内 issue-fetch 健康。**B.2 Phase B review-driven A1 精修**: 原 Δ=generated_at−fetched_at 上界 2×TTL 机制对真实数据近乎无用（collector 1×TTL 门控缓存使 STALE 不可达；fetch 失败 fetched_at=None → 绿真空）；主信号改为「`fetched_at` 缺失（持续 fetch 失败）→ STALE 暴露」，保 AC-2 正交性（瞬时 `fetch_error` + 新鲜 `fetched_at` → OK），Δ 降为次要防御守卫。
- `m7-fleet-aggregation` CAVEAT-age 文档更新：`snapshot_age` 优先用 `generated_at`，mtime 仅旧 schema fallback。

### Notes
- 双动态工作流交付（蓝图 backend-architect+qa-engineer → 核心主 loop 亲实现 → 对抗 review code-reviewer+silent-failure-hunter+knowledge-manager → post_impl 确认 review）；1032 tests（1031 real-green + 1 AC-5 豁免 flaky `test_two_consecutive_runs_diff_zero`，非本 cycle 引入）。SKILL/Agents 数不变（35+7=42, 11 Agents）。

## [1.56.1] - 2026-07-12

### Fixed: 小票并批 — #158 aria-report 版本抽取 + #101 agent-router 摘要表漂移 (agent team recon + release train)

- **#158 aria-report 版本抽取修复**: `skills/aria-report/SKILL.md` Step 2 的 `PLUGIN_VERSION` 从 `grep -m1 '^[0-9]'` 扫 VERSION 人类可读快照 (恒命中围栏代码块内冻结示例串 `1.47.0` — VERSION 真实版本行以 `>` 开头永不匹配, 已确认污染 #152/#154/#156/#159 的版本字段, 连带 `/issue-triage` 版本筛 `gap: behind` 恒假) 改为 `jq -r '.version'` 读 `.claude-plugin/plugin.json` **SOT** (CLAUDE.md 明文: plugin.json 是版本真理来源)。端到端验证: 新命令 1.56.0 / 旧命令复现 1.47.0 / 缺文件 fallback unknown。
- **#158 附带**: recon 全仓 sweep 同款「grep 人类可读文件抽结构化字段」写法 — `state-scanner/references/rules/operations.md` version_source.primary 同款 (参考文档从未接线, collectors/readme.py 实现一直读 plugin.json), 现对齐消除潜在陷阱; `issue-triage/_version.py` Path 3 同款但被 Path 1/2 (plugin.json) 遮蔽, 对 Aria 永不触发, 不改 (有测试锚定)。
- **#101 agent-router 摘要表残余漂移对齐** (逐行对齐 canonical, 同 #99 frontend 行做法): `architecture` knowledge-manager 0.90 → **backend-architect 0.85** (TT-001) / `api-doc` 0.90 → 0.95 (TT-019) / `llm`·`rag` 0.90 → 0.95 (TT-015/016) 为票内 3 处; recon 全表对比**新发现** `React Native`·`Flutter` 0.90 → 0.95 (canonical tech-stack 显式同名行) 一并修。加**表级 canonical banner** (ROUTING_RULES = SOT, 摘要仅扫读; 根治双写漂移 — 历史已两次: #99/#101)。SKILL 1.2.1→1.2.2。Rule #6: 摘要对齐 canonical 语义零变更, smoke+defer (48-run 基线留下次触碰 router 逻辑回归)。
- **#102 (aria-context-monitor) recon 证伪, 零代码关票**: 票内指控架构 (`read_context.py`/`_load_snapshot`/`~/.claude/aria/statusline-snapshot.json`/假读数/无 fallback/`DEFAULT_TOTAL_TOKENS`) 经干净代码 + 全 git 历史核实**均不存在** (报告者自述其 session 工具通道不可靠)。真实架构 (aria-token-telemetry 数据层): relay cache 缺失 → 严格 `source=unavailable` 永无假读数 (有测试) / transcript fallback 完整实现且 proxy 明确标 estimate / relay 路径直接采用 statusLine `used_percentage` 权威值 / `setup_relay.sh` 幂等装配器 + `aria-doctor` 健康自检俱在。票内 4 条建议全部已被现行实现满足。

Skills/Agents 数不变 (35+7=42, 11 Agents)。

## [1.56.0] - 2026-07-11

### Added: 协调机制 claim 生命周期闭环 + 认领强制 + linked_issue 重叠 advisory (coordination-claim-lifecycle-and-overlap)

2026-07-11 双子星撞车实战暴露 DEC-002 Layer L 协调 3 缺陷 (Explore recon 定位): (a) 认领非强制 / (b) track-id 纯字符串匹配看不见"同一件事两个名字" / (c) claim 从不释放永久累积。owner 决策 a=A1 / b=B1 / c=都做含一次性清理。

**Part C — claim 释放生命周期 (defect c)**:
- `scripts/release_gate.py` 新 CLI: acquire (phase1_gate) 的对偶, 按 (归一 track_id, container) 定位释放 — session 无关 (根因: `release_claim` 按 session 定位, 收尾 session 的 fresh session_id 永远找不到原 claim)。释放**全部**同 track 匹配 (多 session 累积常态, review I1); fetch→release→sweep→gc→resilient_push 全 fail-soft; 独立遥测分区 `coordination-release-telemetry.jsonl` (不污染 run_gate 探针计数)。
- `coordination_ref.apply_tree_edits`: 批量 remove/add 单 commit 原语, **CAS update-ref** (base_sha 锚定 read-tree + expected-old-value, 并发写入窗口返回 `ref_moved` 而非静默覆写, review I3)。
- `gc.archive_done_claims` 补真 git 写入 (替换 shipped 以来的 no-op stub); **abandoned 与 done 同 retention 归档** (防 sweep 产物永久累积); retention 改按 `heartbeat_at` (=释放时刻) 计, 长 cycle 的 claim 释放后保留完整 7 天检视窗 (review M1)。
- `gc.sweep_stale_active`: heartbeat 超 TTL 的 active → durable abandoned (跨容器批量)。**TTL = 新常量 SWEEP_TTL (24h), 非 STALE_TTL (30min)** — 无 heartbeat 基建的现实下 (heartbeat() 零生产调用, heartbeat_at 冻结在 acquire), 30min 阈值会把并行活 session durable 判死并从 collision/overlap advisory 面板抹掉 (review C1, 配锁定测试)。
- claim schema: `STATUS_ENUM`/`STATUS_WRITABLE` 增 `abandoned` — 修 latent bug: release 写 abandoned 后 parse_claim 读回即判 invalid 丢弃。
- phase-d-closer 新 **D.2b claim 释放** 步骤 (advisory 非阻塞; 除 exit code 外须看 `push_success` — 本地释放 ≠ 远端可见, review I2)。
- 一次性清理真协调 ref: 4 条 stale release (dec002/followup-99/secretguard×2) + bot runtime-probe sweep + 2 条 GC 归档; 清理后唯一 active = 本 cycle claim (D.2b dogfood)。

**Part A1 — 认领强制 (defect a, 插件内)**:
- ⚠️ **行为变更**: `state_scanner.coordination.enabled` 默认 **false→true** (opt-out)。装 aria-plugin 的项目走 Phase B 会经 phase1_gate 向项目 origin 推 `refs/aria/coordination` (仅协调元数据, 不碰代码分支); 单人单终端项目可显式设 `false`。advisory mode 保证翻转不阻断任何流程。
- phase-b-developer 新 **B.0 REQUIRE claim** + branch-manager 前置: 进 Phase B/B.1 前必须有本 session active claim, 无则先跑 phase1_gate (步骤级 MUST; 诚实边界: 管不到绕过 state-scanner 的自主 bot, orchestrator 维度另行跟踪)。
- doc lock-in 测试 `test_coordination_default_lockin.py` (默认无 python 解析点, config-loader SKILL.md 即 SOT — 机械防回退)。

**Part B1 — 语义重叠 advisory (defect b)**:
- claim schema 可选 `linked_issue` 字段 (additive; roundtrip 向后兼容, 全 6 个 ClaimRecord 构造点穿线防静默丢字段)。
- phase1_gate `--linked-issue`: 写入 claim + 输出 JSON additive 键 `linked_issue_overlap[]` — 同 linked_issue 不同 track-id 的 active claim advisory 告警 (正是双子星"同一批 issue 两个 spec 名"场景), 不改 winner 判定不阻断。
- `collision.linked_issue_overlaps` 纯函数 (reconcile track_id grouping 旁路)。

**兼容性说明**: abandoned/linked_issue 对旧版本读者 (≤1.55.4) 是 additive — abandoned 记录被旧 parse 丢弃后旧读者视 track 空闲可 takeover, 这对 abandoned track 正是正确结局 (review M2); 混版本期仅 `claim_schema_invalid` 告警噪音。

**测试**: 968→1006 (+38)。含: test_release_by_track 从 pytest 裸函数改 unittest (原 4 测试在 stdlib runner 下从未执行 = 假绿, 一并修) + sweep 误杀锁定 + CAS/GC/CLI I/O 契约 + linked_issue CLI 端到端。pre-merge 对抗 review 1C/5I 全修。

Spec: 主仓 `openspec/changes/coordination-claim-lifecycle-and-overlap/`。Skills/Agents 数不变 (35+7=42, 11 Agents)。

## [1.55.4] - 2026-07-11

### Fixed: secret-guard 部件 B 命令位覆盖扩展 + FP 回归修复 (dev-claude spec 部件 B 落地)

采纳 dev-claude L3 spec 部件 B。实现前用 spike 重建正/反例矩阵 (双子星 spike 在其容器, 本机无) + 对抗 FP 扫。

- **FP 回归修复 (v1.55.2 引入的 over-block)**: v1.55.2 的 defect-B fix 把命令位前缀写成 (^|[;&|]|[[:space:]]) — 普通空格被当命令分隔符, 任何以 env 结尾的常见命令被误拦: echo env / kubectl get env / cat env 全部 exit 2。这是我方 v1.55.2/v1.55.3 shipped 的真回归, dev-claude spike 的 FP 矩阵会抓到、我方 ad-hoc 漏掉。修复: 前缀改真命令分隔符 (区分命令位 vs 参数位; 普通空格不再触发)。
- **部件 B 覆盖扩展**: (a) 命令替换 $(env)/反引号; (b) 组合 { env; }; (c) 单层包装器 sudo/nice/timeout/xargs/nohup/stdbuf/doas/env launcher; (d) command env 直接形式 (窄 pattern, 排除 command -v env FP); (e) printenv 始终拦 (printenv KEY 也 dump); (f) env 重定向预存 gap (env > /tmp/leak / nohup env > file, 后缀补 <> 终结符)。
- **env 双重身份保留**: 裸 env / env|grep 拦; env python / /usr/bin/env python3 启动器放行。
- **对抗 FP 扫全放行**: command -v env / python -m venv env / conda activate / git commit -m fix-env-bug / sudo -u env-user / envsubst / printenv_helper / docker run。

> **残留 (fail-safe, 非泄漏)**: 未列包装器 (flock/watch/proxychains 等) + 深层 shell 关键字位仍可能漏拦 —— 按 hook 威胁模型 (防意外泄漏, 非对抗证明) + dev-claude spec AD-3 (包装器残留 fail-safe) 接受, 不声称穷尽。

### 验证
- spike 正/反例矩阵 51/51 (含 code-review R1 的 6 FP + 7 FN 锚点) + 对真 hook 端到端 FP 扫。测试 297->347 (+50)。源码无真 NUL。副本字节同步。

## [1.55.3] - 2026-07-11

### Fixed: secret-guard 加固 — NUL-in-field 绕过 + log_ack 多行 (v1.55.2 follow-up)

v1.55.2 ship 后, owner 发现并发的 dev-claude 容器起了一份更周全的 L3 spec (`secret-guard-bash3-multiline-hardening`), 其 post_spec 审计抓到 v1.55.2 实现的真实缺陷。采纳其发现:

- **NUL-in-field 绕过 (安全 Critical, dev-claude spec Critical-2)**: v1.55.2 用 NUL 分隔字段, 注释断言 "JSON 值不能含 NUL" —— 但那只对**字面** NUL 成立, JSON 的 `\u0000` **转义**可以, jq 会把它解码成真 NUL, 与字段分隔符同形。攻击: command 值含 `\u0000` → 分裂使 `command` 截断成良性前缀 (放行), 真正的 dumper (env/printenv) 溢出到 `file_path` —— Bash 分支从不扫描 file_path → **secret-dump 绕过**。实测 v1.55.2: `ls\u0000printenv` / `echo hi\u0000env | grep TOKEN` 均 exit 0 放行。**修复**: 字段数守卫 —— well-formed 输入恒 4 个 NUL 分隔段, 任何其他数量 (嵌入 NUL / 畸形 JSON) → fail-closed exit 2。
- **log_ack 多行日志 (dev-claude spec qa M-3)**: #157 修复后 `command` 可多行; `log_ack` 把它写进 `guard-bypass.log` (TSV) 会破坏 "一行一条目" 不变量 (裸换行拆成多行 / 嵌入 tab 移列)。净化 payload 的 CR/LF/TAB → 空格。
- **#152 归因订正**: v1.55.2 changelog 称 `^` 锚定由 `e9dc0f7`/v1.26.0 引入 —— 错。git 史 (`git log -S`) 证由 **`e8e847c`** (2026-05-23 从 SilkNode cherry-pick, **先于 v1.26.0**) 引入; `e9dc0f7` diff 零触及 env/printenv 锚定行。dev-claude spec 独立核实在先。

### 未纳入本 hotfix (随 dev-claude L3 spec 落地)
- **命令替换/包装器全覆盖** (dev-claude spec 部件 B): `$(env)` / 反引号 / `{ env; }` / `sudo env` / `nice env` 等命令位识别扩展。该 spec 做了 spike (36/37) + 误报矩阵, 缺此覆盖是 fail-safe 漏拦 (非活可利用洞), 应按其 L3 设计实现, 不在本 hotfix 临时拍。dev-claude spec 转为权威设计 (标注 v1.55.2/v1.55.3 已实现部件 A + re-exec + NUL 守卫 + log_ack; 部件 B 待实现)。

### 验证
- 测试 292→297 (+5 NUL 绕过锁测: ls/echo/nomad 溢出 + Read file_path NUL + 良性对照); NUL 绕过实测修复前 exit 0 → 修复后 exit 2。
- 源码卫生: jq 程序 + 注释用可见 `\u0000` escape, 无真 NUL 字节。
- 副本 `.claude/scripts/` 字节同步。

## [1.55.2] - 2026-07-11

### Fixed: secret-guard 四票并案修复 (#154/#156/#157/#152) — macOS 崩溃 + 多行截断 + 中段逃逸

`hooks/secret-guard.sh` (Rule #7 载体, 默认启用 PreToolUse hook) 两个独立缺陷, 均 `e9dc0f7` (v1.26.0) 引入, v1.26.0–v1.55.1 受影响。`/issue-triage` 四票核对确认:

- **缺陷 A — `readarray` 逐行读** (`:118`, #154/#156 崩溃 + #157 截断):
  - `readarray` 是 bash-4.0+ builtin, macOS 系统 bash 3.2 / zsh 无 → hook 崩溃 fail-closed 阻断**全部工具** (#154/#156)。
  - 逐行读在字段值第一个换行处截断 → 多行 `tool_input.command` 只有第一行进拦截正则 (Rule #7 静默失效, #157)。
  - **修复**: `jq -j` 输出 NUL 分隔 (JSON 值不含 NUL 故为无歧义分隔符) + `while IFS= read -r -d ''` 读入 — newline-safe + bash 3.2 兼容 (无 readarray/mapfile)。源码用可见 `\u0000` escape (jq 运行时产 NUL, 不嵌真 NUL 字节)。
- **re-exec-to-bash guard (zsh 端到端实测揭示的 #154 更深根因)**:
  - 只做 NUL 修复后, zsh **直接执行仍对所有输入 fail-closed** (合法 `ls` 也 exit 2) — Claude Code hook runner 用 `$SHELL` (macOS=zsh) 忽略 shebang, 整个 bash-specific 脚本体 (`read -d ''` / `[[ =~ ]]` / 数组下标 / 进程替换) 在 zsh 下错乱。
  - **修复**: 脚本顶部 POSIX-sh `if [ -z "${BASH_VERSION:-}" ]; then exec bash "$0" "$@"; fi` — 脚本体永远在 bash (3.2+) 执行, 与 hook runner shell 无关。
- **缺陷 B — `^` 锚定正则** (`:463` 等 7 处, #152 中段逃逸):
  - `^[[:space:]]*env(...)` 只匹配命令开头; `;`/`&&`/`||`/`|` 后的 env/printenv 逃逸。
  - **修复**: 前缀改 `(^|[;&|]|[[:space:]])[[:space:]]*` (含换行 — 缺陷 A 修好后多行第 2 行 env 前是 `\n`, issue 建议前缀漏此仍逃逸); bare dump 后缀重构 `([[:blank:]]*($|[;&|]|[[:cntrl:]]))` (pre-merge review Important#1: 原后缀漏 env 后跟 `;`/`&`/无空格 `|` 如 `echo hi; env; x` / `env|grep`; 新后缀 = dump 命令后可选水平空白然后 EOL/分隔符/换行 → BLOCK, 后跟空格+参数 `printenv VAR` → ALLOW; tab 分隔参数保守 over-block 为 fail-safe)。7 处锚定 + 4 处 dump 后缀对称加固。
- **dual-install 漂移根治**: 主仓 dogfood 挂的 `.claude/scripts/secret-guard.sh` 是 2026-05-20 落后副本 (逐字段 jq 完整捕获多行, 掩盖了 #157 回归) — 字节同步为分发版 (`diff -q` IDENTICAL)。

### 验证 (Rule #6 structural substitute + RED-first)
- 回归测试 260 → 286: 16 缺陷 case (7 中段 + 5 多行 + 4 不误拦, RED-first 修复前 11 FAIL) + 4 静态断言 (无 readarray/mapfile + re-exec guard) + 6 zsh 端到端 (条件跑, secret BLOCK / 合法 ALLOW 与 bash 等价)。
- zsh 实测: re-exec guard 前 zsh 全 fail-closed, 后与 bash 等价。
- pre-merge code-review (安全修复)。

## [1.55.1] - 2026-07-09

### Fixed: agent-router 基线层 5 处文本模糊补明 (#99)

v1.55.0 structural fixture 的 48-run ambiguity_notes 收纳的 5 处 pre-existing (v1.0.0 起) 基线层语义空白, 逐处成文 (纯 prose, 0 代码; 不改既有意图行为):

- **关键词匹配语义** (ROUTING_RULES §关键词匹配规则 preamble): 词边界全词匹配 (与 §CAP-1 L1 同准绳, SQL 不匹配 SQLAlchemy) + 大小写不敏感 + 匹配对象 = task 文本 (`files` 路径不参与, 路径信号 FP 专责防双重计分) + 同行多词任一命中每行至多计一次、异行可叠加。
- **task_type 自动推断程序** (ROUTING_RULES §任务类型规则 preamble + SKILL §输入参数): 未传时以 TT 表「触发关键词」为唯一依据, task 文本词边界逐字命中 (非语义联想); 多行命中各自产出候选, 零命中 = TT 类不产出。
- **SKILL 摘要表 frontend 行对齐 canonical**: `frontend/**/*` 行 `general-purpose 0.70` → `frontend-developer 0.85` (FP-022); ROUTING_RULES FP-022~025 补注 1 — frontend-developer 非插件内置 roster, 胜出时按「Agent 不存在」回退 general-purpose, 项目级 `.aria/agents/frontend-developer.md` 存在则正常路由。
- **recommend 兜底条文化** (ROUTING_RULES §Fallback 规则新小节): 候选不足 max_candidates 以 general-purpose 补足末位 (0.50 = 约定填充值非规则得分; 已入池不重复; 至多补 1 条)。
- **threshold 比较语义** (ROUTING_RULES §置信度计算新小节 + SKILL §输入参数): 一律 `>=` 恰等合格, 与 recommend 触发 `< threshold` 及 §CAP-4 R-b 既有 `>=` 互补一致。

SKILL 1.2.0→1.2.1 / ROUTING_RULES 1.1.0→1.1.1; 随手修 ROUTING_RULES footer 陈旧日期 (2026-01-22→2026-07-09)。

### 验证 (Rule #6 smoke+defer, doc-dominant 0 代码)
- 5 处补明逐条对照 #99 原文自查 + 每处 grep 落地验证; 与 §CAP-1/CAP-4/优先级处理/推荐模式触发条件一致性人工核对。
- 全量 fixture 重跑 defer 至下次触碰 router 逻辑的 cycle (v1.55.0 48-run 基线已建立)。

## [1.55.0] - 2026-07-09

### Added: agent-router 项目级 capability 匹配接入 auto 主链 (#153 发现 B)

cesura 实测: `agent-creator` 生成的项目级 Agent (`.aria/agents/database-specialist.md`, capabilities 3 标签) 在 auto 路由**从不进候选池** —— v1.1.0「项目级 Agent 发现」是贴在 SKILL.md 文末的孤儿段 (从未接进 §执行流程主链), step 5 `top_confidence >= threshold` 短路 return 使 FP/TT 命中插件级即收工, 且 ROUTING_RULES 无 capability 评分规则。gap→create→route 闭环在自动路径断裂 (Aria #153 发现 B; 发现 A 原生列表可见性归 M7 agent-lifecycle #128)。本版接线修复:

- **主链接入 (agent-router v1.1.0 → v1.2.0)**: §执行流程 step 3 新增 **3e 项目级 capability 匹配** (主链默认步, 受 `.aria/config.json` `agent_router.scan_project_agents`/`plugin_only` 门控 — 门控最先判定, 跳过支输出 shape 逐字节等同 v1.1.x); step 5 auto 改**两段式**: Stage 1 基线裁决 (基线四类规则 + <0.1 近分降级, 与既有行为一致) → Stage 2 项目级 CAP 挑战 (R-a 序数决定性直派: match_rate==1.0 ∧ |required_caps|≥2 ∧ precision≥0.5 [拦宽标签 generalist]; R-b 有序分支 (0)-(4) 含单标签禁令/基线池空分支/±0.1 护栏)。
- **§CAP 评分规则成文 (ROUTING_RULES v1.0.0 → v1.1.0)**: CAP-1 required_caps 三级确定 (显式传参 [新可选输入参数, 推断-裁决解耦] > L1 词边界机械命中 > L2 闭集受约束语义补充 [negation 恒时/addition 净值<2 启用+上界 3]); CAP-2 off-taxonomy 惰性 (零分且不计 precision 分母, 不错杀带遗留标签真 specialist); CAP-3 公式 (match_rate 覆盖率 + precision 精度); CAP-6 同名保护得分归属 (吸收插件级按名命中 confidence 走基线侧, 防 0.95 FP 静默蒸发; decision_path=baseline + agent_source=project = 同名接管); CAP-7 recommend Top-3 混排。
- **输出契约 additive**: auto_match/recommend 增 `agent_source` / `decision_path` (decision 级单值) / `required_caps_trace` (l1/l2+evidence/negated, 可审计) / `off_taxonomy_tags` / warnings 断言载体 — 仅 3e 实际执行时输出; manual/fallback 与门控跳过支不含 (零回归)。subagent-driver handoff-contract 预留字段 `agent_source` 供给侧接线。
- **缓存 per-file 语义**: 目录 mtime 对原地编辑不敏感的 latent gap (3e 承重后成路由错误源) → `last_full_scan` + per-file (path, mtime[ns], size) stat 集合比对 + `cache_ttl_seconds` 重定义为强制重扫上限 (更严) + 原子写/失败降级直读。
- **周边**: `.aria/config.template.json` 补 `agent_router` 块; taxonomy 头注补 agent-router 消费者; US-011 AC-4/D4/Scope 三锚点 errata + DEC-20260621-001 L13/L21/L90 勘误 (「已实现/那条路正常」对 auto 失实); SKILL L17 header 既有 1.0.0/1.1.0 版本漂移一并修复。

### 验证 (Rule #6 structural substitute)
- structural fixture 16 AC × 双跑 (48 runner 执行, 显式传参 pin 推断-裁决解耦): 正召/不误召/零回归三支 (新旧文本对照 @93b7406)/堵短路/同名接管/宽标签拦截/off-tax 惰性/缓存端到端/推断层 L1+negation/纯插件 =0.1 边界防再犯。R1 21/24 → 回炉 (真歧义: 基线池空分支缺失, 双跑分叉实锤) → 修文本重跑全批。
- 审计: post_spec R1→R4 (152 findings 全处置, 3C 全灭, owner 接受 Rev4); post_planning R1→R4 CONVERGED (unanimous PASS 5/5)。

## [1.54.0] - 2026-07-08

### Added: runtime-probe 泛化 → 归档门声明式可选动态子检查 (#95 follow-up A)
- **通用探针库** `state-scanner/scripts/lib/runtime_probe.py`: coordination_probe (DEC-002 单一用途硬编码件) 泛化 —
  descriptor 值层校验 (五无效形态: 缺必填/类型错/max_age_days≤0/partition 绝对路径或逃逸 repo [含 pathlib 拼接陷阱 +
  NUL ValueError 防御]/enabled_when 中间段非 dict) + `probe(descriptor, repo, now)` 四态判定 (pass / warn 四形态 /
  skipped [config 缺失与 unparseable 分型 reason] / invalid)。
- **声明面**: spec 作者活跃期在 proposal.md frontmatter 自写 `runtime_probe:` (partition/symbol 必填, max_age_days/
  enabled_when 可选); `lib/frontmatter_block.py` 新叶子 (自 collectors/openspec.py 物理 move `_FRONTMATTER_RE`/
  `_frontmatter_block`, 单一 SOT) + 受限 YAML 子集 stdlib 手写解析 (2-space scalar 子键 + 行尾注释剥离 + 文本层
  五拒绝形态 [深嵌套/flow-style/锚点/多行值/tab 缩进]); 声明作者手册 `references/runtime-probe-declaration.md`
  (含 L3 前置条件: L2/proposal-only spec 声明不评估零痕迹, designed + 测试锁定)。
- **归档门折入** `lib/spec_complete.py::gate_result`: 有声明才评估, **fail-toward-warn 单调** (pass 不变+note / warn
  抬升**绝不 block** / 已 block 不降不升 / skipped 低调 note / 声明无效→warn 无法核验); probe-warn **双写**
  warnings[] + unverified_claims[] (`{claim: "runtime_probe:<symbol>"}` 复用 #95 双下游: warn_overlay 持久化 +
  d_payload/D auto-issue 兜底); 条件性字段 `gate_result.runtime_probe` {outcome,count,reason,symbol,ts} (无声明键
  整体缺席, 禁 null 占位); 全异常兜底 (崩溃→warn 照常产出完整裁决; known-limitation: crash 不入 D tracker — gate
  自身故障归错 owner 论证, SOT 明文)。**无声明 spec 零动作逐字节不变** (SC-1: 118 归档 + 6 活跃全语料 v1.53.0 vs
  新代码同树双跑 diff=0)。
- **归档写入契约** (openspec-archive SKILL.md Step 1 schema 补注 + Step 2 warn_overlay): runtime_probe 结果
  {outcome,count,ts,symbol} 仅探针自身 outcome∈{warn,invalid} 时与 unverified_claims **同批落盘** (R3 内容归属,
  与门级 verdict 来源正交); **同名键 merge-append 规则** (SC-10 E2E 首次连续流程行使实证契约缺口后裁决: 结果字段
  追加进作者声明 mapping, 不删改作者字段、不产生 YAML 重复键; 作者值非块 mapping 走降级路径结果不落盘, 信号由
  claims 承载) + dry_run 回显扩展 + `runtime_probe_written` additive flag; phase-d-closer SKILL.md additive 提及。
- **coordination_probe.py 薄壳化**: 委托通用库; 四种既有可达状态输出+exit **逐字节不变** (`coordination-gate-invocation`
  check 零改动); 唯一有意行为变化 = read-failure 假绿修复 (旧 `OK (-1 ...)` exit 0 → STALE 类消息 exit 1)。

### Tests
- test_runtime_probe.py **57** (三态×形态矩阵 + fencepost ts==cutoff 含语义 + CRLF + 恒-pass 可证伪 harness [SC-8]) /
  test_spec_complete.py **77** (折入全路径 + IO 边界 soft_errors + block 组合 + fault-injection + L2 蒸发行为锁) /
  test_coordination_probe_cli.sh **10** (v1.53.0 实测 golden 四态逐字节 + read-failure unreadable 判别) /
  test_archive_gate_integration.sh **67** (SC-10 正控 merge-append + 负控矩阵 [pass 不落盘/混合场景/skipped/invalid/
  裸 scalar 降级] + `_staleness_days` 3 天判别式) / resweep_zero_regression.sh (SC-1 + required-corpus 守卫)。
  python 全套 968。
- dogfood (SC-7): TASK-018 phase1_gate CLI 真调 (production telemetry 记录 + `coordination-gate-invocation` 转绿) +
  TASK-019 真分区 probe=pass 一次性观测。

### 审计
- Phase A: post_spec R1→R4 + post_planning R1→R3 CONVERGED。pre-merge 4 视角 (code-reviewer / silent-failure-hunter /
  qa / tech-lead): R1 (1C/7I/13M) → R1-fix (4 代码修 + 测试锁 + SOT 三处回传) → R2 (3 PASS + 1 窄幅 REVISE) →
  R2-fix → R3 **零新 finding CONVERGED**。R1 Critical (L2 声明蒸发) 裁决为行为 per spec (R3 裁决) + 三面补课
  (SOT 披露/作者文档前置/测试锁), owner 可在 merge 签字时复议。
- Rule #6: 确定性探针/折入逻辑以 unit+integration+E2E+一次性真分区 dogfood 替代 AB benchmark (#95 同款 disposition)。

## [1.53.0] - 2026-07-05

### Added
- **#95 归档 gate 硬化 (C 分级证据闸 + D auto-issue)**: openspec-archive/phase-d-closer 归档时新增
  tri-state 完成声称真实性证据闸 —— **C-block** 高置信死代码 (集成声称点名符号有 Python 定义但生产零语义引用,
  如 Layer L `phase1_gate` 有测试却无生产接线); **C-warn** 模糊声称写 `unverified_claims` frontmatter + ack;
  **fail-toward-warn** 默认 (未分类/无定义/搜索降级恒偏假阴, 不误 block 合法归档)。**D auto-issue** 归档不吞
  未完成 (deferred/unverified → 单一 owner 幂等 Forgejo tracker, headless 默认, 非-Forgejo 降级草稿, API 失败可见)。
  延伸 #134 archive-completeness-gate (complete 字段正交)。`lib/spec_complete.py` 新增 `gate_result()` + `--gate` CLI。
- 测试: test_spec_complete.py 60 (golden 负例 + 5 类正控 + N≥8 语料 + fail-soft 注入 + C1 authoritativeness);
  新增 test_archive_gate_integration.sh 端到端 (paper-fix guard); 全 116 归档 sweep 仅 golden 1 block (SC 零影响)。

### 审计
- post_spec R1→R5 CONVERGED (R1 否证初版 Gate B checkbox 交叉核对 → owner B→C); post_planning R1→R4 CONVERGED;
  pre-merge code-review (code-reviewer PASS + silent-failure-hunter 1C/2I 全修: 搜索 authoritativeness / CLI fail-toward-warn / claim surfacing)。
- Rule #6: 确定性 gate 以测试+dogfood 替代 AB (disposition 待 owner sign-off)。

## [1.52.0] - 2026-07-05

### Added: 交互 session 防重复 — Layer L advisory 接活 + 结构化 carry-id + 运行时探针 (DEC-20260704-002)

双子星 (两个并行交互 session) 各自独立做同一 Spec 后 push 才发现重复。排查暴露双层病理: (1) carry-forward 是无主、无稳定 id 的自由文本待办队列; (2) Aria 早为此造过 Layer L 防护 (`multi-terminal-coordination` v1.22.0, 2,934 行有测试引擎) 但 `run_gate()` **零生产调用点** —— 母 spec `tasks.md` 2.5/P3 勾 `[x]` 却 `layer-l-integration.md` 自陈 TASK-024 集成 deferred, 是 aria-plugin #95「勾选完成 ≠ 运行现实」的活样本。本版**不退役、不重建**, 把 Layer L 从死代码接活成 advisory 认领 (完成 TASK-024)。

- **接线 + advisory (P1)**: `phase1_gate.run_gate` 新增 `mode` 参 (默认 advisory) + 新 CLI 入口 (AI 编排层经 subprocess 调, 对齐 `layer-l-integration.md:15` Design A —— Phase B 启动前调, 非 scan.py)。advisory 下 7b clock_skew / 7c occupied / step9 push-fail / 7a self-resume 四路径**放行 = 跳过 abort/yield, 无条件写+推自己 claim + 返回分化 surface** (advisory-over-hardlock, DEC-20260519-001 #1); **复合路径 augment 不覆写** (保留 max_clock_skew_seconds/winner, R2-Major-B 最危险路径不静默); block 模式保留原语义。`state_scanner.coordination.mode: advisory|block` (config-loader 默认 advisory, ⊥ 既有 `.enabled`)。
- **结构化 carry-id + 稳定身份 (P2)**: `standards/conventions/session-handoff.md §2.3` + `templates/session-handoff.md §6` 加 `{id, desc}` carry-id schema (kebab `carry-<slug>`, 禁冒号 —— `derive_track_id` 不译 `:`; 留 §6 prose 不进 frontmatter 向后兼容)。handoff-write 改用机械 `handoff_autofill.py --owner-container` (复用 `identity.get_identity().owner_container`) 填 frontmatter, 根除手填漂移 (实测 6 种不一致值破坏 collision 分类)。
- **遥测 + 运行时探针 + AB (P3)**: append-only `.aria/coordination-telemetry.jsonl` **结构性分区防伪** (生产分区仅私有 `_gated(_source="production")` 可达, 唯一调用点 = CLI `_main`; public `run_gate` 无 source 参 / `run_gate_synthetic` 强制 harness → 无法虚增)。`coordination_probe.py` custom-check 断言生产分区有 **14 天内**记录 (防再退化死代码, #95 修法示范)。合成双-session `dedup_harness.py`: 可证伪 (control 臂复现 #94 漏检) + 预注册决策规则 (检出≥90%/假阳性≤5%/摩擦≤500tok)。
- **文档 + dogfood (P4)**: 母 spec archive `ERRATA.md` (归档后回溯纠错) + CLAUDE.md/layer-l-integration.md doc-sync + Rule #6 structural substitute。Aria 主仓 dogfood: `coordination.enabled=true` + 真调 run_gate (claim 推 shared `refs/aria/coordination`, 探针 PASS)。
- **质量**: run_gate **首个直测** (此前零测试死代码) + 31 dedicated tests (advisory 13 / telemetry 13 / backcompat 6, 全绿, 0 回归)。双轮 code-grounded 多-agent 对抗审计: R1 抓 2 Critical + 8 Important 真实假绿洞 (advisory 复合覆盖 / 探针无新鲜度 / source 可伪造 / harness 死分支) 全修 + 新锁测 → R2 CONVERGED (0 Critical)。关 aria-plugin [#94](https://forgejo.10cg.pub/10CG/aria-plugin/issues/94) / 部分回应 [#95](https://forgejo.10cg.pub/10CG/aria-plugin/issues/95)。

## [1.51.0] - 2026-07-03

### Changed: secret-scan 诚实降级 — PostToolUse redaction 撤宣称, 转 warn-only 检测器 (aria-plugin #91 A)

`secret-scan.sh` (PostToolUse) 长期宣称"redact secret-shaped output before reaching LLM"。经 claude-code-guide 查官方 hooks-guide 坐实: PostToolUse **架构性无法** 改写已产生的 tool_response (line 891 "PostToolUse hooks can't undo actions since the tool has already executed"; 无 `updatedToolOutput`; `suppressOutput` 不影响 model 所见)。redaction 是空操作, 且多处文档/运行时输出的"REDACT"宣称会致 operator **过度信任**。

- **`secret-scan.sh`**: 保留完整检测机器 (patterns + PEM 预扫 + 计数); 删死的 redact-reemit emit 路径; 命中改发 `hookSpecificOutput.additionalContext` (告知 Claude 按已泄露处理、勿复述) + `systemMessage` (提醒 operator 轮换) —— 二者为 CC 官方支持渠道; **不改写 tool_response**。运行时串 REDACTED→DETECTED, log tag `SCAN-REDACT`→`SCAN-DETECT`; 内部计数 sentinel 中性化 (`<secret-scan-counted:tag>`); scope-based 清全文 redact-design 残迹 (intensional, 排除 L124 input-parsing)。
- **cross-repo 文档诚实化**: `aria/README.md` + `README.zh.md` (L33/L153/L154) + `standards/conventions/secret-hygiene.md` (§5.1 表格 + §5.2 exit semantics 撤"tool_response 已被改写"字面假声明 + 44→49 cases) + `shell-jq-crlf-hygiene.md` L14 —— 全撤"REDACT/output 兜底"宣称, 明确 secret-scan = detect+warn, **唯一可靠层 = PreToolUse `secret-guard`**。
- **测试**: `secret-scan.test.sh` 47→**49 PASS** (断言 redacted-output→warning-emitted; content-fidelity 测试重构非空转 [结构性缺席 tool_response + CR 检测]; 新增 exit-0-on-match + jq-missing)。secret-guard.sh (part①) 零改动, 260 回归绿。
- **防御反馈闭环** (检测→记录→反哺 PreToolUse) 拆独立 cycle [aria-plugin #92]。
- Rule #6: hook (非 Skill) 用 deterministic 回归 substitute。post_spec **R4 3/3 PASS CONVERGED** (轨迹 R1→R2→R3→R4 = 3→2→1→0 REVISE)。DEC-20260703-001。

## [1.50.2] - 2026-07-01

### Fixed: secret-guard 拦截 shell rc / login-env 文件读 (grep 缺口) — token 泄露事件根治

2026-07-01 Aether 凭据轮换中,AI 为诊断执行 `grep FORGEJO_TOKEN ~/.bashrc`,把刚轮换出的新 token 明文打进 tool output → 当场泄露、被迫二次轮换。双重缺口:(1) `grep` 不在任何 reader alternation 里(只有 cat/head/tail/...);(2) `.bashrc`/`.profile`/`.zshrc`/`/etc/environment` 等 login-env 文件不在 secret-bearing 文件列表(常存 `export SECRET=` 行)。

- **PreToolUse `secret-guard.sh`**: 新增 pattern,`(cat|grep|egrep|fgrep|rg|head|tail|less|more|strings|awk|sed)` 读 `.bashrc`/`.bash_profile`/`.zshrc`/`.zprofile`/`.profile`/`.bash_aliases`/`/etc/environment`//`/etc/profile` → BLOCK(`SECRET_GUARD_ACK_PATH` 可覆盖)+ ssh-wrapped 变体。`grep` 首次进 reader 集(此前完全缺失)。
- **回归**: 254 → **260 PASS**(6 新用例);benign 非-rc 读不误伤(`about-bashrc.md` 无点不匹配)。
- **已知待办**: PostToolUse `secret-scan.sh` 的 output redaction 在当前 Claude Code 版本**不生效**(实测 `sk-ant-fake` 假密钥原样透出;CC 不认 PostToolUse stdout content-mutation)→ 分层防御第二层塌,PreToolUse 是唯一可靠防线。跟踪 [aria-plugin #91](https://forgejo.10cg.pub/10CG/aria-plugin/issues/91)。

## [1.50.1] - 2026-06-26

### Changed: session-closer 触发消歧矩阵内联自包含 (第三方无需 standards 子模块)

session-closer SKILL.md「我应该用这个 Skill 吗？」加**触发消歧速查表** (易混词 对话收尾/写交接/收尾阶段 → 期望命中 skill) inline, 让第三方项目 (不 vendor aria-standards) 也有自包含的路由消歧依据。standards §1.3 保留为完整方法论 SOT (周期 vs 会话单元论证 + 5 层 enforcement); SKILL.md 速查为操作快查, 非完整复制 (避免大块 drift)。纯 doc 自包含改进, 无逻辑/测试变更。Skill 1.0.0→1.0.1。

## [1.50.0] - 2026-06-26

### Added: session-closer skill (会话维度收尾仪式, 正交于十步循环 Phase D)

新 user-facing **leaf skill** `session-closer` —— 把"对话收尾"做成与开发周期收尾 (phase-d-closer) 正交平级的会话仪式:

- **AI 对话内省优先** (一等公民): step1 未完成线程/待办 + step2 待固化经验 (结构标记 `[候选 memory]`/`[未写下经验]`)。
- **机械 autofill 兜底** (backstop): handoff_autofill 交叉核验补漏 (snapshot 有但 AI 没提 → flag) + consistency_check 四维 advisory + closeout_trigger context 压力 nudge。3 脚本 + 49 单测 + 真 snapshot 集成测试。
- **共享 handoff-write SOT**: 复用既有 `phase-d-closer/references/handoff-mechanics.md` (引用不复制, 无第二份 ref)。
- **trigger 消歧根治**: phase-d-closer description 中度 rebind (删「写 session handoff」+裸「收尾」, rebind cycle-explicit + 负向消歧); session-closer 强绑会话词; standards §1.3 周期vs会话收尾消歧节 + 矩阵 (第三方 load-bearing)。
- **leaf 终结**: 写完 handoff 即止, 检出未归档 cycle 仅 advisory 提议, 不调 phase-a/b/c/d (advisory-over-hardlock)。
- phase-b/c context-monitor step 接 closeout_trigger (喂 token_telemetry 输出)。

Source: session-closer-synthesis Spec (DEC-20260625-001, supersedes 搁浅的 session-closeout-internalization, 复用 ~70-80% 实现)。post_spec R1 REVISE×3 [既有 ref 复用 + collector 字段漂移修正] → Rev1 → R2 PASS×3 unanimous; code-review I-1/I-2 真形态假绿修复; Rule #6 capability AB +13.3pp owner sign-off。

**Skills: 34 → 35 user-facing + 7 internal = 42 total**。standards 1.1.0→1.2.0。

## [1.49.0] - 2026-06-21

### submodule pointer regression gate: warn → block flip (#124 Two-phase rollout 执行单元)

Flips C.2.4.5 submodule pointer regression gate default `mode` from `warn` to **`block`**, per parent Spec `aria-submodule-pointer-regression-gate` (v1.28.0) Two-phase rollout 承诺。

**Flip 依据 (Trigger B + owner risk-accept)**: hard-date Trigger B + minimum-observation guard ≥3 gate executions (实测 **5**, all mode=warn / verdict=PASS) + tripwire green (**4 clean host-cron runs**, independent backstop) + FP rate **0%** (0 WOULD-BLOCK events)。owner risk-accept sign-off 2026-06-21 (executions 聚集 2 ship 事件 + index.lock 重试虚增, 字面阈值满足但严格独立观察=2 — owner 接受)。决策记录 `.aria/decisions/2026-06-21-v1.49.0-block-flip.md` (主仓)。

**§A 3 处 default flip**:
- `scripts/submodule_gate.sh:33`: `MODE="${ARIA_SUBMODULE_GATE_MODE:-warn}"` → `:-block}` (runtime SOT)
- `phase-c-integrator/SKILL.md:450`: inline doc-Bash 同步
- SKILL.md config 表 / Two-phase rollout / verdict 三态 / mode 参数表 全部 warn-default → block-default 现在时 (保留 v1.28.0 历史叙述行)

**新测试 T-flip-12**: unset `ARIA_SUBMODULE_GATE_MODE` → 默认 block (regression exit 1)。锁定 flip。15 PASS / 0 FAIL (was 14)。

**Backward-compat**: `mode="warn"` legacy opt-out / `mode="off"` emergency bypass / env-var override 优先级 > config — 全部保留。

**§B 作废**: 原 `.forgejo/workflows` schedule cron 追加已被 host-cron 迁移取代 (v1.41.0 R-fix-2); tripwire 经 host-cron `0 4 * * 0` 运行。

Skills 数不变 (34+7=41)。Spec `aria-submodule-gate-block-flip` 归档。

## [1.48.0] - 2026-06-21

### agent-team-audit 项目级 audit agent 增补 (#145)

**问题**: `agent-team-audit` 选择 step 3 写死静态 matrix (3 触发点 → 固定 4 内置 agent 子集), 从不消费 `.aria/agents/` 项目专属 audit agent。`agent-gap-analyzer → agent-creator → .aria/agents/` 生成链已建成 (含 capabilities tags), 但 audit 消费方永不选入项目 agent。reporter 实证: 项目 security-auditor (shell-safety/ssh-egress) 抓到 tech-lead/code-reviewer 视角抓不到的 Critical, 当前 audit 架构用不上。

**修复**: step 3 拆 **3a 固定基线 + 3b 项目级 capabilities 增补**:
- `.aria/agents/` 中 capabilities 命中检查点"增补白名单"的项目 agent 加入审计批次 (复用 agent-router `.aria/agents/` 发现范式, 不另造; 冷路径直读 frontmatter, `.aria/cache/project-agents.json` 仅可选加速)。
- matrix 新增"增补 capabilities 白名单"列 (pre_merge/post_implementation: `security-audit`, `performance-optimization`; post_spec 空), 锚定 `capabilities-taxonomy.yaml`。
- **判据 = 专有标签阈值 (非 baseline 减法)**: code-reviewer 已带 `security-audit` → 减法会盖住项目 security-auditor, 故用显式白名单, 命中即加入 (基线通用维度 + 项目专家纵深互补非冗余)。
- **augment-only** (非 override): 基线永远跑, 项目 agent 纯加法。
- 增补 agent 受 `max_parallel_agents` 节流但不丢弃 (分批串行)。
- 降级零回归: `.aria/agents/` 空 / 无命中 / 字段缺失skip / 空list合法 → 纯基线 (逐字节相同)。

**文档同步**: SKILL.md (step 3a/3b + 触发点表 Agents 列 + 输出格式分母=基线+增补) + agent-selection-matrix.md (白名单列 + step 3b 算法 + 并发调度) + audit-points.md (各 `agents:` 字段注记; mid_post_spec 标注不在增补范围)。

**边界**: 与 M7 agent-lifecycle **正交** (M7=项目 agent 物化到 `.claude/agents/` 原生加载侧; 本=audit 消费侧)。OOS: agent-creator 写 `.claude/agents/` (让给 M7) / override 语义 / 扩 taxonomy 细粒度标签 / 改 agent-router / experiment 转正。`agent-team-audit` = experimental (默认关), 能力随 experiment 转正才可用。

**Rule #6** (prose/process skill): structural fixture (5 文件: 4 fixture agent [security-auditor 命中 / doc-helper 通用不命中 / malformed 缺失skip / empty-caps 空list合法] + 1 算法 trace) + AC-5 dogfood (Aria 无 `.aria/agents/` → 纯基线零回归确认)。post_spec R1 REVISE → Rev1 7 项全落地 → R2 CONVERGED (unanimous PASS 2/2); code-review Phase 1 PASS + Phase 2 I-1/I-2/M-1/M-2 全收。

**Skill 版本**: agent-team-audit 1.0.0 → 1.1.0。Skills 数不变 (34+7=41)。

## [1.47.0] - 2026-06-19

### Issue-sweep release train — 4 cycles / 6 issues (#69 #54 #95 #79 #32)

一次性执行 "纯 AI 可独立完成 + 现在值得做" 的 open issue 批 (M6/M7 等待期填空)。4 个 cycle 各走完整十步循环 (Rule #1 OpenSpec + Phase A + 独立 agent-team 对抗 review), 共享 release 分支增量实现, 一次 Phase D 打包发版。Rule #6 = deterministic structural + dogfood-by-construction (无自动化多-agent 审计 AB harness)。

- **Cycle A — secret-guard 扩 exfil 覆盖 (#69)**: Aether v1.28.0 14 天 dogfood 报 5 个 FN; **实测 triage 确认 v1.46.5 仍全漏 + 6 额外探针**。RED-first: 16 BLOCK 探针 + 4 FP guard → 加 regex (base64 reader / 非标准 ssh key 名 `\.ssh/id_[A-Za-z0-9_]+` / `.docker/config.json` / Vault HTTP `-H X-Vault-Token:` + `hvs.{24,}` / kubectl `-- sh -c` 包裹 / scp·rsync·cp·tar|ssh·wget exfil-to-destination)。254/254 测试零回归。agent-team 2-lens (code-reviewer + 对抗 hunter) 修真 FP (scp `/private/` macOS / X-Vault-Token 文档提及 / hvs. 短 id / tar `.sshconfig`) + bypass (dd `bs=` 位置 / cp key-as-EOL-dest)。

- **Cycle B — audit runtime-reality 检查项 (#54 + #95)**: agent-team-audit/audit-points.md 加 **数据可用性** (#54: 断言引用历史 git/外部/环境数据时机械核实存在, **verdict-load-bearing** 缺失→REVISE/FAIL 非观察性) + **框架约定** (#95: package.json 探测 framework 验证 route export/routing/directive 约束) 检查项 (post_spec + post_implementation) + 横切检查原则节。phase-b-developer 加可选 B.2.5 framework build 验证 (config-gated, advisory, **tri-state** `not_configured`≠pass)。spec-drafter Framework Constraints 提取。config-loader `phase_b_developer.framework_build_check` (3-way parity, 默认 no-op)。

- **Cycle C — mid_post_spec 条件触发检查点 (#79)**: Phase B SMOKE/集成测试暴露 spec 漂移 → 暂停 → single-round (max_rounds=1) scope-limited mini-audit → append-only spec amendment (含 neutralize 要求防 amended-and-ignored) → resume。新检查点贯穿 config (checkpoints+teams+trigger, 默认 off) + audit-engine (列表+single-round 约束+proposal-class anchor) + audit-points (新节+material-vs-incidental trigger 判别) + phase-b-developer (B.drift flow)。agent-team review 补齐 4 处 engine-internal 契约 (pre-merge 完整性 gate **排除** mid_post_spec — 事件条件触发可合法不产报告; max_rounds clamp; anchor 分类; blocking 表)。

- **Cycle D — tdd-enforcer 安全代码 commit 分离 (#32)**: `security_commit_separation` (= issue 的 `level_3_strict`, 改名避开 "Level 3: Superpowers" strictness 歧义), strict/superpowers 下强制安全代码 (auth/credential/secret/acl/check) RED commit 与 GREEN commit 分离 (Aether #42: bundled commit 致 test-first 不可验)。schema (默认 enabled=false) + SKILL 检测节 (2 档升级路径 strict block+[skip-tdd] / superpowers no-bypass) + 参考 **commit-msg hook** (项目 opt-in, 不接入 Aria hooks.json) + strict.json 示例。agent-team review 修参考 hook 真 bug (pre-commit 读错 commit→commit-msg / `test_*.py` 前缀 + top-level `tests/` 锚 / 安全 grep word-boundary 防 authority/oauth/healthcheck 误命中 / advisory 行 self-negating 删除)。

Skills 不变 (34 user-facing + 7 internal = 41). 4 OpenSpec 归档。

## [1.46.5] - 2026-06-14

### submodule-gate telemetry — gate completes + records execution under the hook timeout (R-fix-1 follow-up)

block-flip 重启诊断 (owner Path A)。**Level 1** telemetry bug 修复 (R-fix-1 follow-up, 无独立 issue)。

- **根因**: R-fix-1 (v1.40.0) 加的 `submodule-gate-telemetry.sh` PostToolUse hook 以 WARN 模式跑 `submodule_gate.sh` 记录执行, 但 gate 的 `log_execution` 在 per-submodule `git fetch origin` **之后**。Aria 有 3 个 submodule, aria/aria-orchestrator 的 origin 是 forgejo (Cloudflare Access 后, ssh 慢/hang)。fetch hang 超过 hook 的 `timeout 15` → gate 被杀于 log_execution 前 → **0 executions 记录** (block-flip D+14 Trigger C 根因持续)。2026-06-14 复现 exit 124。
- **修复**:
  - `submodule_gate.sh`: WARN/telemetry 模式 **跳过** per-submodule fetch (O(N)→O(1); 用本地 refs, WARN 仅 advisory); superproject + (block 模式的) per-sub fetch 用 `bounded_fetch` (timeout 包裹防无限 hang, Windows 无 timeout 时 fall back bare git)。block/merge-flow 路径 fetch 行为不变 (authoritative)。
  - `submodule-gate-telemetry.sh`: gate-wrap `timeout 15` → `25`。
  - `hooks.json`: telemetry hook `timeout 20` → `30`。
- **验证**: WARN 完成 9s + 记录真实 PASS 执行; block 32s 不变 + 记录; gate 14 PASS (新增 scenario_11: WARN origin 不可达仍完成+记录) / hook 7 PASS / state-scanner 821 OK。
- **意义**: telemetry 修复后 future ships 的 gitlink bump 真实累积 executions → 满足 block-flip Trigger B 的 ≥3 minimum-observation guard (tripwire 已绿 2 clean host-cron runs) → 后续真数据 flip。见 `.aria/decisions/2026-06-07-v1.40.0-block-flip.md` + `openspec/changes/aria-submodule-gate-block-flip/proposal.md`。

## [1.46.4] - 2026-06-13

### coordination-ref lib `_run` timeout ceiling (F2-minimal) — never hang on stalled git op

F2 收口 (minimal slice; #141 follow-up, 无独立 issue)。**Level 1**。

- **问题**: `lib/coordination_ref.py::_run` 无 timeout → phase1_gate 里 coordination git op (fetch/push to remote) 网络卡住会**无限挂起** (collector `_run` 有 timeout, lib 的没有 — F1 时标为 F2-class)。
- **修复**: 加 `timeout: int = 30` (对 tiny coordination ref + 亚秒级本地 plumbing op 极宽松, 不误失败合法 op) + `except subprocess.TimeoutExpired → (124, "", "git command timed out after 30s")` (stderr 含 "timed out" → `fetch_coordination_ref` 分类为 network) + #131 None-guard `(result.stdout or "").strip()`。
- **故意跳过 rc 对齐**: FileNotFoundError 保 `-1` (非 collector 的 `127`) —— lib callers (`_ref_exists_local` 等) 判 `rc < 0` 检 not-found, 对齐到 127 会破坏 (F1 code-review 已 flag)。这是两 `_run` 唯一刻意分歧。
- **deferred** (低价值 + 风险 refactor, opt-in phase1_gate 默认关): 两 `_run` impl 的 full consolidation (dedup) + coordination_fetch 分支头载重耦合解耦 → backlog。
- **测试**: `TestRunTimeout` (3): default-timeout 传参 (mock kwargs) + TimeoutExpired→124 (不传播/不挂起) + fetch timeout→network 分类 (与 benign-absent gate `rc==128` 隔离)。**88 coordination 测试全过** + 全套件 821 绿。code-review **PASS** (全 11 个 lib `_run` callers 核验优雅处理 rc=124 + rc-对齐跳过正确)。Skills 不变 (41)。

## [1.46.3] - 2026-06-13

### coordination-ref-lib-run-parity (F1) — lib `_run` #61+#143 parity + benign-absent

收口 F1 (#141 code-review silent-failure-hunter M2 派生的 out-of-scope follow-up; 未开 issue)。**Level 2**。

- **根因**: `lib/coordination_ref.py` 有**自己的 `_run`** (独立于 `collectors/_common._run`)。#61 (UTF-8 crash-safe) + #143 (LC_ALL=C locale) 两次 `_run` 加固只改了 collector 那个 → 本地 _run ① 非英文 git locale 下 auth/network 英文 stderr 匹配失灵; ② C-locale + 非 ASCII 协调内容 (claim YAML owner/notes, 经 `git show refs/aria/coordination:<path>` 读) → `text=True` 严格解码 **UnicodeDecodeError 崩溃** (try 只 catch FileNotFoundError/OSError; #61 当初要防的崩溃在此仍在)。`fetch_coordination_ref` 错误分类无 benign-absent → coordination ref 不存在误判 `fetch_failed`。
- **TG-A**: 本地 `_run` 加 `encoding="utf-8", errors="replace"` (#61) + `env={**os.environ, **(extra_env or {}), "LC_ALL": "C"}` (#143; LC_ALL=C 末位非覆盖, extra_env=GIT_INDEX_FILE 正交仍生效)。**只加 #61/#143**; collector _run 额外有的 timeout / TimeoutExpired→124 / None-guard 留 **F2-class** (不声称完全 parity)。不 import collectors (layering: lib 低于 collectors)。
- **TG-B**: `fetch_coordination_ref` auth/network/else 分类**之前**加 benign-absent 三重 AND 闸 (`rc==128 AND "couldn't find remote ref" in err_lower AND REF_NAME.lower() in err_lower`, 镜像 collector `_is_benign_coordination_absent`, 用 lib 自己的 REF_NAME 复制非 import) → absent ref = `success=True, ref_updated=False` → `health_check_fetch` 不再误标 `partial_fetch`。`ref_updated=False` 双义 docstring 注明 (无 caller 在 success=True 时 branch)。
- **可达性低** (调用链 phase1_gate **opt-in 默认关** → health_check_fetch → fetch_coordination_ref; health_check 在 acquire_claim 写完 ref 后跑 → benign-absent 罕见) 但是**真实潜在崩溃/locale 隐患**, 消除两个分叉 `_run` 的加固缺口。
- **TG-C 测试** (强制 lib-直测, 非 mock wholesale 绕过): `test_coordination_ref_lib.py` 7 测试 — env 断言 (patch `lib.coordination_ref.subprocess.run` 捕 env, **host-locale-agnostic** 可证伪) + extra_env 共存 (GIT_INDEX_FILE + LC_ALL 仍 C) + benign/converse-非benign/wrong-ref/auth 分类 (真打 fetch_coordination_ref 仅 mock 内部 _run) + crash-safe (真 subprocess 喂坏字节)。**97 coordination 测试全过 under LC_ALL=C** + 全套件 818 绿 (modulo 已知 timing flake)。
- **流程**: post_spec **CONVERGED** (R1 2/3 REVISE 3 major 全为"测试落点太松允许 mock 绕过真 code path" → Rev1 强制 TG-C lib-直测 → R2 3/3 PASS)。code-review **PASS** (env merge / benign 闸 / health_check trace / layering 全经源码+实地 git 复现验证)。Skills 不变 (41)。

## [1.46.2] - 2026-06-13

### track-board-coordination-stale-bar (#144, F5) — coordination-ref fetch-failure yellow advisory

Fixes Forgejo Aria [#144](https://forgejo.10cg.pub/10CG/Aria/issues/144) (F5, 源自 #141 code-review silent-failure-hunter #5)。**Level 1** (render-only, 无 OpenSpec)。

- **half-silent failure**: Fetch 1 (分支头) ok + Fetch 2 (coordination ref) **非 benign 失败** 时, `coordination_fetch` 返回 `success=True` / `degraded=False` + emit `coordination_ref_fetch_failed` soft_error (进 snapshot `errors[]` + exit 10)。但 `render_track_board` 原只读 `degraded`/`cached` → 多终端协调看板**全绿无提示**, 用户无视觉感知协调数据已陈旧。
- **fix**: `render_track_board` 加非阻塞**黄条** `⚠ 协调 ref 未取到 (网络/超时), 队友协调数据可能陈旧 (分支视图仍新鲜)`, gate 在 `errors[]` 的 `coordination_ref_fetch_failed` —— **唯一无误报判别器** (该 error kind 仅 Fetch-2-非 benign 路径 emit; code-review 验证: 备选 `coordination_ref_present is None` 单独会误报 Fetch-1-fail-no-cache 路径)。`degraded` 时红条 (`⚠ 离线`) 优先, 黄条 yield。
- **测试**: `test_p1_layer_h.py` TestCaseF (6): 触发 / 与 track 行共存 / degraded 红条优先 / clean 无黄条 / 无关 error 不触发 / errors[] 缺 key fail-soft。全套件 **810 绿** via canonical runner (modulo 已知 timing flake `test_two_consecutive_runs_diff_zero`, render-side 不碰 normalize)。code-review **PASS** (errors[] 耦合决策经验证优于备选; M-1 fail-soft 断言加固)。
- docs: `track_board.py` 模块 docstring offline/cache 指示符表补黄条。无 schema/collector 改动。Skills 不变 (41)。

## [1.46.1] - 2026-06-13

### state-scanner-git-stderr-locale-hardening (#143 fixed + #142 wont-fix) — _run 强制 LC_ALL=C

Fixes Forgejo Aria [#143](https://forgejo.10cg.pub/10CG/Aria/issues/143) (F4) + closes [#142](https://forgejo.10cg.pub/10CG/Aria/issues/142) (F3, wont-fix); 均源自 #141 code-review silent-failure-hunter。

- **#143 fix**: `collectors/_common.py::_run` 继承进程 locale → 多个 collector (coordination_fetch benign 闸 + `_classify_error` / multi_remote / issue_scan) 匹配**英文** git/网络 stderr 文本, 非英文 git locale 下失灵 (benign 闸 false-negative spurious soft_error + 错误误分类)。`_run` 注入 `env={**os.environ, "LC_ALL": "C"}` 强制 git 英文诊断, 全 git-collector 受益。与 #61 `encoding="utf-8"` **正交** (LC_ALL 管 git 诊断文本; encoding 管字节解码 — commit/ref/path 字节直通在 LC_ALL=C 下 md5 一致, 实测)。`LANG=C` 冗余 (LC_ALL 折叠所有 LC_*) 故省。
- **#142 wont-fix**: ls-remote `--exit-code` 实测对 absent 与 ACL-hidden ref **同 rc=2** → git 协议层**无法区分** absent-vs-hidden (#142 标题目标不可达)。ls-remote decline (LC_ALL=C 落地后 benign 文本匹配已可靠, ls-remote 仅剩边际 race-catch 不值 +1 网络往返)。auth-masked silent 隐患保持 **documented-limitation** (#141 已 log.info + docstring/schema 注记缓解; Aria repo 级 ACL 下不可达)。
- **测试**: env 断言测试 (`mock.patch` `subprocess.run` 捕获 env kwarg, **host-locale-agnostic** 可证伪 — 闭合 "C-locale CI 下 803 绿循环论证" gap) + CJK 直通真测 (实际 `git log --oneline` 路径, 含 CJK+emoji+箭头全 subject 断言)。全套件 **805 绿** via canonical runner (modulo 已知 timing flake `test_two_consecutive_runs_diff_zero`, 非本变更); **138 git-解析 collector 测试全过 under LC_ALL=C** (零回归)。
- **流程**: post_spec **CONVERGED** (R1 2/4 REVISE 3 major [#142 收口语义 / 803 循环论证 / CJK 命令 --format=%s→--oneline] → Rev1 → R2 4/4 PASS unanimous)。code-review **PASS** (M-1 CJK 全 subject 断言已加固)。docs: `_run` + coordination_fetch benign 闸 docstring + schema 注记 (英文假设 → 已由 LC_ALL=C 强制保证)。schema_version 保持 `1.0`。Skills 不变 (41)。

## [1.46.0] - 2026-06-12

### state-scanner-coordination-fetch-resilience (#141 软错误① + aria-plugin #75) — coordination_fetch 拆两条 fetch

Fixes Forgejo Aria [#141](https://forgejo.10cg.pub/10CG/Aria/issues/141) 软错误① + aria-plugin [#75](https://forgejo.10cg.pub/10CG/aria-plugin/issues/75) (同一 bug 两处跟踪; triage `partial-repro`/`major`/`next-cycle`, [comment-12658](https://forgejo.10cg.pub/10CG/Aria/issues/141#issuecomment-12658))。`collectors/coordination_fetch.py` 把 `+refs/heads/*` 与 `refs/aria/coordination` 合成单条原子 `git fetch`。远端从未发布 coordination ref 的项目 (即多数**未用多终端协调**的项目, 如 SilkNode) → 整条 fetch **每次 rc=128 失败** + `+refs/heads/*` 分支头连带不刷新 + 每次扫描发 spurious `coordination_fetch_failed` soft_error (exit 10)。

- **拆两条独立 fetch**: Fetch 1 (`+refs/heads/*:refs/remotes/<remote>/*`, 分支头, 载重, 先跑) + Fetch 2 (`refs/aria/coordination`, 仅 Fetch 1 成功后)。Fetch 1 失败 → **短路**不跑 Fetch 2 (远端不可达时协调状态不可知)。
- **benign 三重 AND 闸**: coordination ref 缺失 (`rc==128 AND "couldn't find remote ref" AND "refs/aria/coordination"`, 求值**先于** `_classify_error`) = 良性"未发布" → 不发 soft_error, `success` 保持 True。真 network/auth/timeout 失败 (rc=124/127 或异措辞 rc=128) 仍 surface。
- **新增 additive `coordination_ref_present`** (True/False/None): 写入 cache payload, cache-hit/stale-serve 读回保稳定, **不进** normalize DROP_KEYS (None 由 null-drop 处理仍稳定)。`success`/`degraded` 重锚定 Fetch 1。legacy cache (无 key) 读回 None 兼容。
- **测试** (Rule #6 deterministic substitute): 新建 `tests/test_coordination_fetch.py` **12 测试** (benign 闸 4 + 7 场景 a-g + legacy cache); 全套件 **803 全绿** (除 1 已知预存 timing flake `test_two_consecutive_runs_diff_zero` — live-repo age 字段, 与本变更无关)。dogfood: no-coord sandbox (真 git remote) → success+present=False+无 error (旧代码此处 fail); Aria 自身 (有 coord ref) → present=True 零回归。
- **docs**: `references/state-snapshot-schema.md` **新建** coordination_fetch SOT section (此前 undocumented) + `phase-1-collectors.md` L41 重写 + 模块 docstring + DROP_KEYS 裁定注释。
- **流程**: post_spec **CONVERGED** (R1 4/5 REVISE 8 major → Rev1 → R2 5/5 PASS unanimous)。code-review: aria:code-reviewer **PASS** + silent-failure-hunter findings → 已知限制文档化 (git absent-vs-hidden ref 歧义 / English-locale 假设, Aria 部署不可达) + **3 follow-up** (F3 `ls-remote --exit-code` 硬化 / F4 `LC_ALL=C` / F5 track_board 黄条)。`lib/coordination_ref.py::fetch_coordination_ref` 同有 benign 缺口但属 distinct Layer L 路径 → out-of-scope follow-up。schema_version 保持 `1.0` (additive)。Skills 不变 (41)。

## [1.45.0] - 2026-06-11

### cross-worktree-handoff-discovery (#139) — 跨 worktree 交接断链修复 (Phase 1.15b)

Fixes Forgejo [#139](https://forgejo.10cg.pub/10CG/Aria/issues/139) (triage `confirmed` 4/4, [comment-12467](https://forgejo.10cg.pub/10CG/Aria/issues/139#issuecomment-12467)): 单人多 worktree 并行时, 上 session 把 handoff 写在 feature worktree (分支未合 main), 新 session 默认在主 worktree 启动 → `scan.py` 按 cwd 采集**读不到**他树最新 handoff, 新 session 被引导进错误状态 (2026-06-04 SilkNode cut2-batch1 实地事故)。设计 SOT: Aria 主仓 `docs/decisions/DEC-20260611-002-cross-worktree-handoff-discovery.md` (brainstorm 3 决策 [纯机械发现 / 两级语义+epoch 仲裁 / advisory 引导] + post_spec R1 FAIL 5M+7m → R2 PWW N-1..N-9 → R3 PASS)。

- **新 collector `handoff_worktrees.py`** (Phase 1.15b, 紧随 1.15): `git worktree list --porcelain` 枚举, 复用 `handoff.py` 抽出的 `_resolve_latest` helper (单份 H5 pointer→mtime 逻辑, `collect_handoff` 逐字段零回归) 解析各树最新 handoff, epoch 域按 frontmatter `updated-at` 仲裁全局最新 (`Z`/offset 兼容无 py3.11 floor; tie → current-tree-wins / other-vs-other path 字典序)。全局最新落他树时输出 additive 顶层字段 `handoff_worktrees.global_latest_elsewhere`。纯机械发现**零 frontmatter schema 变更** (DEC Q1: 事故根因是"发现不了"非"声明不够"; 加字段会破 #137 E1 head-8 窗口)。
- **阶段 2 advisory 引导**: `global_latest_elsewhere != null && status=="active"` → 提示 `EnterWorktree` 切过去续 track (编号选项 [1]切/[2]留/[3]先看, advisory-over-hardlock 非自动切; 非 Claude Code 环境降级 `cd` 指引)。`done`/`abandoned`/`legacy` 仅列表展示不触发 (仲裁字段诚实, Phase 2 gate on status)。
- **配置** `state_scanner.worktree_scan.{enabled (默认 true), max_worktrees (默认 8)}` + env `ARIA_WORKTREE_MAX_SCANNED` (新 resolver `resolve_max_worktrees_scanned`, 三层镜像 #71)。软错 `worktree_enumeration_failed` / `worktree_unreachable` (含 prunable) / `worktree_scan_cap` (warn-only) / 树内失败带 worktree path 前缀; 他树**不发** #137 `handoff_frontmatter_missing` (防 errors[] 污染 E2)。`enabled` vs `enumerated` 机读可分 (config-disabled 无 enumeration 软错; R2 N-1)。
- **附带覆盖**: Step 1.17 `handoff_multibranch` 仅扫 `refs/remotes/origin/*`, worktree 分支未 push 时多 track 看板失明 — 本 collector 在本机维度覆盖此盲区 (triage 增量情报)。
- **测试** (Rule #6 substitute, deterministic collector): 20 collector + 27 resolver = **47 新测** (739→786 全绿, `collect_handoff` 零回归); dogfood = Aria 真树 no-op (`others=[]`) + sandbox e2e 跨树发现 (triage case-4 事故场景修复)。8 文档同位更新 (SKILL collector 计数 14→15 + state-snapshot-schema + recommendation-stages + output-formats + phase-1-collectors + RECOMMENDATION_RULES + layer-l-integration 互引 + json-diff-normalizer Rule 2 留白)。**不含 standards 变更** (零 schema 改动红利)。Skills 不变 (41)。

## [1.44.0] - 2026-06-11

### audit-drift-guard (#17) — audit-engine 多轮审计原始目的锚定 (Drift Guard)

Fixes aria-plugin [#17](https://forgejo.10cg.pub/10CG/aria-plugin/issues/17) (triage `confirmed`, [comment-12282](https://forgejo.10cg.pub/10CG/aria-plugin/issues/17#issuecomment-12282)): challenge 多轮审计的收敛判定只测四元组集合稳定性, **不测"是否还在讨论最初那个问题"** — 集合稳定 ≠ 命中原始目的, 对抗式讨论可从 anchor 漂走且被"全员合并"放大。设计 SOT: Aria 主仓 `docs/decisions/DEC-20260611-001-audit-drift-guard.md` (brainstorm 4 决策 + post_brainstorm 19-agent/3 轮 23 修订 + post_spec R3 PASS)。

- **Step 0 Anchor 固化** (audit-engine SKILL.md): Round 1 前一次性 `{checkpoint, primary_goal, in_scope[], out_of_scope_hints[], source_sha}`, 审计周期内不可变; 5 级 per-checkpoint fallback 链 (proposal Why/Goal → change_id 解析 → brainstorm_decisions [post_brainstorm 调用契约三点, brainstorm/SKILL.md caller 侧同步] → issue/PR 标题 degraded → 全缺 fail-soft 不阻塞)。
- **Step 5 Drift Check** (challenge-mode-schema): 独立轻量 drift-checker (内部调用非审计 agent, 30-60s 独立超时不占轮预算, **fail-open** 瞬断按 <warn 处理) 逐条分类 on-topic/adjacent/off-topic → `drift_ratio = off_topic / all`; per-mode 分母显式 (challenge = decisions ∪ objections, obj- 低置信分类); 联合判空除零; partial anchor (`anchor_scope_empty`) 降维不跳过。
- **三档处置** (可配 `audit.drift_guard {warn_threshold: 0.2, refocus_threshold: 0.5, convergence_mode: false}`): `<warn` 正常 / `[warn,refocus)` Warning + 强制 `unanimous_pass=false` 延迟一轮 (仅 convergence; challenge 仅标注) / `>=refocus` → **REFOCUS_ROUND** (消耗 max_rounds 配额防活锁, `is_refocus` 标签, 输出替换 stability 基线, 剔出 oscillation keys_N_2 序列) + `consecutive_refocus_count>=2` → **DRIFT_TERMINATED** 独立终局态 → verdict=FAIL (drift override, 走既有 FAIL owner 决策流程, **不发明硬中止**)。四终局优先级: CONVERGED → DRIFT_TERMINATED → OSCILLATION → MAX_ROUNDS_EXHAUSTED。
- **报告 schema** (additive, 防 #125/#126): frontmatter `drift_terminated/drift_check_skipped/is_refocus` 无条件默认 false (oscillation 同构) + `drift_metrics` 章节 (per_round 三类计数 + converged_on_anchor); verdict 恒裸枚举, 计算规则单 SOT (report-storage §Verdict); 旧报告缺字段 = drift_ratio 0 不告警。
- **scope**: challenge 默认开 / convergence opt-in / post_closure 屏蔽。dispatch 契约 Drift Guard 字段小节 + drift-checker 8-field 排除。
- 纯 prose + schema (9 文件, 无 Python); AC-1~7 grep 模式串机械验收全过; Rule #6 doc-existence substitute; dogfood = 本 Spec post_implementation audit 须产出非空 drift_metrics。Skills 不变 (41)。

## [1.43.0] - 2026-06-10

### handoff-frontmatter-enforcement (#137) — frontmatter content enforcement 两层

Fixes Aria [#137](https://forgejo.10cg.pub/10CG/Aria/issues/137) (triage `partial-repro`, [comment-12236](https://forgejo.10cg.pub/10CG/Aria/issues/137#issuecomment-12236)): multi-terminal frontmatter **注入机制已存在** (模板 v1.22.x+ 5 字段 + 派生规则), 但三层零 enforcement — ad-hoc handoff 静默落 legacy, 多 track 看板 owner=unknown 且无人知道 (SilkNode 2026-05-31 实地)。修复 = **enforcement 而非注入**:

- **E1 D.3 写后自校验** (`phase-d-closer` execution-steps.md 子步 2b + handoff-mechanics.md 前置节): `head -8 <doc> | grep -cE '^(track-id|owner-container|phase|status|updated-at):'` 须 ==5, 不足按模板派生规则补齐重验 (warn-then-fix 非硬 abort, advisory-over-hardlock per DEC-20260519-001); 不得带缺字段 handoff 进 latest.md pointer 更新。
- **E2 scanner soft warning** (`collectors/handoff.py`): Phase 1.15 对 **resolved latest doc** (`latest_path`, pointer **与 mtime fallback 双路径** — mtime 正是 ad-hoc 事故主场景) 缺 §2.3.1 frontmatter 时发 `handoff_frontmatter_missing` soft warning + additive 字段 `handoff.latest_frontmatter_missing: bool` (exists=False / stat-failed 恒 False; read_text OSError 完全静默 fail-soft; 不 bump `snapshot_schema_version`)。仅 latest 目标 — 历史 legacy 不刷屏。
- **standards**: session-handoff.md 新 **§2.3.7 content enforcement** 独立小节 (与既有 location enforcement 5 层明确区分)。
- **Tests**: 8 新测 (731→739) — pointer/mtime 对称用例对 (防 pointer-only 误实施漏网) + 历史 legacy 静默 + exists=False/stat-failed/OSError 三边界; 既有 3 测随 additive 字段/happy-path 语义同步更新; 真树 dogfood 零误报。Level 2 Spec, post_spec R1/R2→落地→R3 PASS 收敛。Skills 不变 (41)。

## [1.42.0] - 2026-06-10

### archive-completeness-gate (#134) — 禁止归档"仅 Phase A 收敛、实施未做"的 spec

Fixes Aria [#134](https://forgejo.10cg.pub/10CG/Aria/issues/134) (triage `partial-repro`, [comment-11974](https://forgejo.10cg.pub/10CG/Aria/issues/134#issuecomment-11974)): 归档闸门四漏洞 — (a) Level 2 无 tasks.md 即无 gate; (b) checkbox 全勾 ≠ 实施完成; (c) `skip_verification`/`--force` 无痕绕过; (d) state-scanner 无 converged-but-unimplemented 区分, 活体案例 block-flip (`Status=DEFERRED`→`unknown`) 端到端静默逃逸。设计 SOT: `docs/decisions/DEC-20260609-001-archive-completeness-gate.md` (brainstorm 4 决策 + post_brainstorm 19-agent/3 轮 + post_spec 25-agent/4 轮 + verification 2 轮 PASS)。

- **`state-scanner/scripts/lib/`** (new package, 契约 A 单一可执行 complete SOT):
  - `spec_complete.py`: `is_spec_complete(spec_dir) -> {complete, reason}` 纯函数 + thin CLI (JSON + exit 0/1/2)。`complete := (tasks.md 存在 AND 全[x] AND 无 carry-forward 注释) OR (normalized Status == 'done')`; tasks.md absent → 仅 Status 决定 (堵 gap-a vacuous truth); **archive-ready={done} only** — `implemented` (=awaiting verify) 不放行, 防 gap-b 等价重开。三入口同 verdict: scan.py import + openspec-archive Step1 / phase-d-closer D.2 经 Bash 调同一脚本。
  - `carry_forward.py`: `_CARRY_FORWARD_RE` + `_extract_carry_forward_annotations` 从 `collectors/openspec.py` 物理上移 (regex 单一来源, 消除 spec_complete↔openspec 循环引用; openspec.py 双上下文 re-export 向后兼容)。
- **`collectors/openspec.py`** (契约 B 消费侧 + D3 surface):
  - archive 循环读 proposal.md frontmatter `archive_type` → `archive_items[].archive_type: str|null` (additive; stdlib-only fail-soft, soft_error key=`archive_type_unreadable`)。
  - 新增 `design_deferred[]` surface 字段: 谓词 `¬complete ∩ (unknown ∪ (approved ∧ staleness≥30d) ∪ {reviewed,active,implemented})`; staleness = frontmatter `updated-at` 优先 / mtime 回落, N=30 hardcode。fresh-approved (<30d) = 合法在飞态不卷入; `{in_progress,ready,pending}` 由 priority_items 别处 surface。complement-invariant 4 合法桶无第三态 (verification r1 抓出 fresh-approved 黑洞 → r2 数学封闭 11 态 + 真树绿跑)。
  - `pending_archive` 保持 `st=='done'` + 注释锚定 `_normalize_status` 唯一 SOT。
- **`openspec-archive/SKILL.md`** (D1 写入侧 gate): Step1 = already-archived 前置 abort → Bash 调 `spec_complete.py` 完成 gate (不再 AI 解释 prose) → 默认 BLOCK; `--archive-design-only` + `reason` (≥10 非空白) 逃生舱; Step2 三路径 (正常更新 Status / design-only 仅 frontmatter 追加 `archive_type: implementation-deferred` + `archived_reason` / dry_run 不写); dry_run 三路输出 (示例 3a-3d); `--force` DEPRECATED; `skip_verification` 收口 (仅跳 checkbox 校验不绕 Status gate; 旧用法 WARN+abort 不静默降级)。
- **`phase-d-closer`** (堵 gap-a Level 2 旁路): D.2 `skip_evaluation` 三路 (无活跃→skip / `spec_complete.py` exit≠0→skip 不归档 / complete→进归档), SKILL.md + references/execution-steps.md 同步, 删旧裸 `has uncompleted tasks` 判定。
- **standards** (D4 惯例显式废弃): phase-d-closure.md Step10 五处 (完成判定移入 Execution 第 1 步 + §2 checklist 改 L2/L3 分支条件句 + `--no-validate` DEPRECATED) + README.md D.2 加 "(requires implementation verified, not Approved-only)" + project.md 生命周期图改图 (archive 前置条件 + Approved→[design-only]→archive 支线 + 废弃直接 Approved→archive)。新规: **归档 = 功能完成; 设计定稿是 in_progress milestone 非归档理由**。
- **Schema**: `state-snapshot-schema.md` 两 additive 字段 (`archive_type` + `design_deferred`) 注释 + backward-compat 子表; **不** bump `snapshot_schema_version`。`operations.md` 漂移修正 (values 枚举按 `_normalize_status` 真实 codomain; condition `status == done`)。
- **Tests**: 32 新测 (697→729) — spec_complete 真值表 19 + design_deferred/round-trip/invariant 13; 真树 dogfood: block-flip 落 `design_deferred` ✅, 3 个 fresh-approved spec 不卷入 ✅, 100 历史 archive 零误报 ✅。Rule #6 deterministic substitute。Skills 不变 (41)。

## [1.41.0] - 2026-06-08

### aria-submodule-gate-operationalize TG-2 (R-fix-2) — tripwire host-cron migration

**Completes the Spec** (TG-1 shipped v1.40.0). The post-merge tripwire workflow failed 5/5 dispatches (runs #7–#11): the Forgejo Actions runner cannot clone the `ssh://forgejo@...` submodules (no forgejo credentials; forgejo behind Cloudflare Access); `actions/checkout@v4 submodules:true` fails ~6s. Per-run logs unreachable via API (404) + web (CF) → root cause tentative-confirmed via evidence chain (Spec task 2.0 degraded path). **OQ2=(c): migrate to host-cron.**

- **`scripts/submodule-tripwire-audit.sh`** (new standalone): faithfully ports the workflow's inline audit — HEAD~1-vs-HEAD per-submodule gitlink ancestry (`ls-tree` SHAs + `merge-base --is-ancestor`; first-time/removed/no-change skip; `cat-file -e` guard avoids false MISS on incomplete fetch). Writes `submodule-gate-misses.jsonl` heartbeat (`tripwire_run`) + miss (`tripwire_miss`, additive superset — no strict-schema consumer). Optional dry-run / Forgejo issue-filing. `set -u` empty-array guard (portable to old Bash on uncontrolled host). Runs via host cron where forgejo IS reachable (§Install), sidestepping the runner→forgejo wall.
- **`.forgejo/workflows/submodule-gate-tripwire.yml`** (Aria main repo): marked DEPRECATED-for-execution with migration banner → host-cron script. v1.29.0 `schedule:` cron NOT added (block-flip deferred; host-cron supersedes).
- **Dogfood**: ran on the real Aria repo → exit 0 clean + wrote the FIRST successful tripwire telemetry record (vs the Actions runner's 5/5 failures).
- **Tests**: 10 new (`test_submodule_tripwire_audit.sh`: forward-clean / backward-MISS / divergent / dry-run / no-.gitmodules / no-change / multi-submodule) = Rule #6 substitute. Zero regression: gate replay 13/13.
- **Code-review**: Phase B.2 PASS — I-2 (empty-array guard) + M-2 (real newlines in issue body) + M-4 (cat-file -e false-MISS guard) + M-3 (multi-submodule test) applied; I-1 (misses.jsonl additive superset, no consumer) confirmed.

**TG-1 + TG-2 complete → Spec `aria-submodule-gate-operationalize` archived.** block-flip mechanism-level unblocked (gate records executions [TG-1] + tripwire runnable [TG-2]); restart needs ≥3 real executions accumulated + tripwire green (owner). Skills unchanged (41; adds a standalone script, not a skill).

## [1.40.0] - 2026-06-07

### aria-submodule-gate-operationalize TG-1 (R-fix-1) — gate telemetry in git-direct ship

**Trigger**: block-flip D+14 defer — submodule pointer regression gate recorded 0 executions over the 14-day window (10 PRs merged, but git-direct gitlink bumps bypass the phase-c-integrator flow that runs the gate). This ships TG-1 (R-fix-1) so git-direct ship accumulates gate telemetry. TG-2 (R-fix-2 tripwire runner failure) remains infra-gated.

- **`submodule_gate.sh`**: new `submodule-gate-executions.jsonl` — every gate invocation appends one record (incl. PASS / forward-bump / no-change), so `total_gate_executions` is a DIRECT count rather than inferred from warns+blocks+overrides+PR-merge推算. `log_execution` at Summary derives overall verdict (PASS/ALLOWED/BLOCK/ERROR). Additive; existing 4 telemetry files + 13-scenario replay test unchanged.
- **`hooks/submodule-gate-telemetry.sh`** (new PostToolUse Bash hook, OQ1=(a′)): on a `git commit` whose HEAD touches a submodule gitlink (awk-anchored on raw mode columns `:160000`/`160000` — not a substring grep, so paths/SHAs merely containing "160000" can't false-trigger), runs the gate in forced WARN mode (`timeout 15` wrapper) → records the execution. PostToolUse → structurally cannot block (zero lockout risk); three no-op guards (non-commit / no `.gitmodules` / non-gitlink commit) prevent telemetry noise. CRLF-safe (`jq | tr -d '\r'`).
- **`hooks.json`**: registered PostToolUse Bash entry (timeout 20).
- **Constraint honored**: does NOT reroute git-direct ship through phase-c-integrator (agent-team over-engineering guard).
- **Tests**: 7 new (`hooks/tests/submodule-gate-telemetry.test.sh`: gate PASS execution recorded + hook trigger + 4 no-op cases incl. path-containing-160000) = Rule #6 deterministic substitute. Zero regression: gate replay 13/13, secret-guard 225, secret-scan 47, crlf-shim 8, jq-crlf-guard 7.
- **Audit**: post_spec 2-round CONVERGED (R1 qa REVISE [AC path-specific→drift] → Rev1 AC path-agnostic → R2 unanimous PASS 3/3). Phase B.2 code-review PASS (0 Critical/0 Important; Minor #1 anchoring + #2 timeout fixed).
- Spec `aria-submodule-gate-operationalize` stays in `openspec/changes/` until TG-2 ships. Skills unchanged (41; this adds a hook, not a skill).

## [1.39.0] - 2026-06-05

### state-scanner-git-operation-awareness (#135) — interrupt collector 检测 git rebase/merge-in-progress

**Cycle**: state-scanner-git-operation-awareness (#135) — triage `confirmed`/`major`/`next-cycle` → Phase A (post_spec 2-round CONVERGED) → Phase B full cycle (TG-A/B/C + 21 测 + dogfood + code-review)

**问题**: `/state-scanner` 的 interrupt collector (`collectors/interrupt.py`) 只读 `.aria/workflow-state.json`，**检测不到 git 层 in-progress 操作** (rebase/merge/cherry-pick/revert/bisect)。dogfood 实证 (#133 ship 遗留的暂停 rebase)：仓库实际处于暂停 rebase (`.git/rebase-merge/` 存在)，但 snapshot 报 `interrupt.status=none` 且 `detached_head=False` (rebase 暂停态 `git branch --show-current` 仍返回 master) → 阶段 2 可能给出 checkout/分支推荐破坏中间态。

**TG-A — `git.py` 采集 `git_operation_in_progress`**:
- 新增 `_detect_git_operation` (+`_resolve_git_dir`/`_rebase_detail`/`_has_unmerged`)。经 `git rev-parse --git-dir` 取 git dir (superproject 返回相对 `.git` → 显式 `is_absolute()` 后 join project_root，不依赖 CWD；worktree/submodule gitfile 间接返回绝对路径)，检测 `$GIT_DIR/` 标记：`rebase-merge`/`rebase-apply`→rebase, `MERGE_HEAD`→merge, `CHERRY_PICK_HEAD`→cherry_pick, `REVERT_HEAD`→revert, `BISECT_LOG`→bisect；优先级 rebase>merge>cherry_pick>revert>bisect。
- additive 字段 `git.git_operation_in_progress {operation, has_conflicts, detail}`。`has_conflicts` **条件求值** (仅 `operation != none` 才跑 `git diff --diff-filter=U`，省 clean 仓库常态开销)。fail-soft 双 soft_error kind (`git_dir_unresolved` / `git_operation_probe_failed` / `unmerged_probe_failed`)，不阻断其余 git 采集。

**TG-B — 阶段 2 消费 (与 `interrupt.status` 正交，不篡改)**:
- `RECOMMENDATION_RULES.md` 新增 `git_operation_in_progress` 规则 (**priority 0.5 最高**) + `references/rules/advanced-rules.md` 详细 YAML block：`operation != none` → 降级/阻止含 checkout·分支操作的常规推荐，引导先 `git <op> --continue`/`--abort`，`has_conflicts=true` 措辞升级。
- `SKILL.md` 阶段 0 + `references/recommendation-stages.md` prose 描述 git 操作安全闸。

**TG-C — schema + 6 文档同步 (Rule #3)**:
- `references/state-snapshot-schema.md` 记录新字段 + 明确 `snapshot_schema_version` 保持 **"1.0" 不 bump** (nested optional additive)。
- `references/phase-1-collectors.md` git 行注新子字段；`references/interrupt-recovery.md` 决策树补 git 层并行感知分支 + "两路信号正交、互不篡改" 边界。

**测试 + 质量**:
- **21 新测** (16 `test_git_operation_detection.py`: 6 单标记 + 2 多标记优先级 + worktree git-dir + 真冲突/合成无冲突 + fail-soft + wiring AC-1/AC-3; 5 `test_git_operation_rule.py`: 规则结构性存在 + 字段引用 + has_conflicts 升级 + 正交)。**712 全绿零回归** (唯一 `test_normalize_snapshot` 失败为 time-ago 跨分钟 timing flake，本 cycle 未触碰，隔离复跑 PASS)。
- **dogfood**: 真 rebase 中间态跑 `scan.py` → `operation=rebase` + `detail="refs/heads/master; onto a9665fb"`，复算 triage case-1 (由报 none 变为报 rebase)。
- Rule #6: deterministic/structural skill substitute = collector 单测 + 规则结构性测试 + dogfood (per `feedback_deterministic_structural_skill_rule6_substitute`)；description 未改 → 无需 /skill-creator AB。
- **post_spec 2-round CONVERGED** (R1 REVISE/PWW 5-agent → Rev1 关全部 4 OQ + 锁 TG-B 三落点 + 写实 AC-2/AC-3/AC-5 → R2 全票 PASS 5/5，全部 R1 findings 撤回)。Phase B.2 code-review PASS (0 Critical/0 Important，Minor #1 `_has_unmerged` rc!=0 soft_error 已补)。

**向后兼容**: ✅ 纯 additive；clean 仓库 `operation:"none"` 行为与 v1.38.0 完全一致。Closes Forgejo Aria #135。

## [1.38.0] - 2026-06-03

### state-scanner-output-cap-hardening (#71 + #72) — 输出字段骨架 + 分支扫描上限可配置

**Cycle**: state-scanner-output-cap-hardening (#71+#72) — Phase A (Approved 2026-06-01 R2 unanimous) → Phase B full cycle (OQ3 owner warn-only / OQ4 reconcile 10 核心块)

**TG-B (#71) — `MAX_BRANCHES_SCANNED` 三层可配置**:
- `collectors/_common.py` 新增 `resolve_max_branches_scanned(project_root) -> int`，结构镜像 `resolve_forgejo_hosts` 的 env > config > default 优先级链，但显式处理 int 域 footgun：env `ARIA_HANDOFF_MAX_BRANCHES` (try/except 非数字) / config `state_scanner.handoff_multibranch.max_branches` (`isinstance int and not bool` 拒 bool 子类陷阱 + 拒 float/str) / 每层独立 `≤0 → 回退下一层` (env="0" 落到 config 非 default) / default 20 (向后兼容)。
- **上界 warn-only** (OQ3 owner 决策 2026-06-03)：超推荐上界 500 仅 `log.warning` 并**返回用户原值**，绝不静默 clamp / 改写用户意图。
- `collectors/handoff_multibranch.py` 移除硬编码 module 常量 `MAX_BRANCHES_SCANNED` (无外部引用)，改 per-run resolver；cap soft_error 文案 / docstring / 注释全同步动态值。
- `.aria/config.template.json` 文档化 `state_scanner.handoff_multibranch.max_branches` (3 层优先级 + 上界 warn-only 说明)。大仓 (远程分支 > 20，实证第三方仓 440) 调高此值根除 `handoff_multibranch_branch_cap` 软警告 + multi-terminal 看板静默失效 (覆盖 20/440 < 5%)。

**TG-A (#72) — 输出字段层骨架 + 防再漂移**:
- `SKILL.md` 输出格式 L146 从「区块名清单」扩为 **10 条带 ` — 关键字段` 的编号骨架** + 条件子块注 (README同步/Forgejo配置/插件依赖/Skill-AB)。根因：v1.32.0 progressive-disclosure 把字段级骨架移到 `references/output-formats.md`，AI 不读 reference 就只能凭记忆补字段 → 字段层漂移。降级原则保留。
- **OQ4 reconcile (TG-A.0 锁定)**：canonical = 10 核心块不 collapse；README/Forgejo/插件依赖/Skill-AB 为条件子块。10 块在 output-formats.md 全部已存在 → `references/output-formats.md` **不动** (符合 out-of-scope，它没坏)。
- **自动 sync-check 测试** `tests/test_output_format_sync.py` (6 测)：断言 10 canonical header 在 SKILL.md 骨架与 output-formats.md **双向一致出现** + 块数=10 + 每块有字段分隔符 → 把「格式完整性」变成确定性断言，补上 v1.32.0 AB 漏测的根因 (progressive-disclosure 再漂移防护)。

**测试 (Rule #6 deterministic/structural substitute)**: `tests/test_max_branches_resolver.py` 39 测 (35 resolver: env/config/default/int 域 fail-soft/边界/上界 warn-only/直接层解析器 + 4 cap-application monkeypatch: default/env override/config override 不触发/<cap 不触发) + `tests/test_output_format_sync.py` 6 测。全量 **676 测 green**，零回归 (一过性 `issue-cache-freshness` timing flake 已诊断排除，与改动无关)。Skills 不变 (34 user-facing + 7 internal = 41)。Closes Forgejo aria-plugin #71 + #72。

## [1.37.0] - 2026-05-31

### concurrent-session-upm-safety (#133) — 并发多 session UPM/handoff 安全

**Cycle**: concurrent-session-upm-safety (#133) — Phase A (合并双 Spec + (a)/(c) re-audit CONVERGED) → Phase B full cycle

**主解药 (convention, standards)**:
- 新建 `standards/conventions/concurrent-session-write-safety.md` — 并发安全写法约定 (Problem-1: 共享区 append-friendly / per-session 隔离 / followup sub-row / bare-pointer 单写) + AI 记录外部状态硬证据自律 (Problem-2: 禁 updated_at 软代理, 引 RETURNING/exit-code/显式 timestamp)
- 因果定位 (audit C1): PR merge thrash 是 write-time git 冲突, advisory 检测拦不住, convention 结构改写才是 forcing function

**辅助早发现 (advisory, advisory-over-hardlock)**:
- `tracks_multibranch.collision` 持久化字段 (additive): 新建 `lib/collision.py` 单一真理源 `classify(tracks)->{kind,groups}` (cross_owner/self_multi_container/none), collector 持久化, renderer 改读 (消除 phantom-field 分叉)
- 切口2: state-scanner 推荐规则 1.54 `concurrent_churn_detected` — collision.kind!=none 且 coordination.enabled==false → advisory (与 phase1_gate 按 enabled 严格互斥)
- 切口1: phase-d-closer D.1 `fetch_gate.py` — 写 UPM 前 fail-soft fetch + behind-check (触及 UPM→强提示), credential 不泄漏 + null-guard

**测试 (Rule #6 substitute)**: collision 16 tests (含真实-collector fixture) + fetch_gate 11 tests; convention dogfood AC-D1~D4 翻转对照。

## [1.36.0] - 2026-05-30

### Added / Fixed — `shell-jq-crlf-hardening` (#132 follow-up): systematic Windows-CRLF hardening of jq consumption

**Why**: #132 (secret-guard fail-closed on Windows) was one instance of a class — Windows native jq emits CRLF, and bash consumers strip only `\n`, leaving `\r` on every captured value. This Spec hardens all plugin shell scripts + builds a regression moat.

**CR-handling decision table** (gate/comparison value → strip; data body / jq -n constructor → leave):
- `secret-scan.sh`: type-check (:116) + tool (:118) strip trailing CR — under CRLF the type gate tripped and silently SKIPPED redaction (secret leak). `content` (:123) is the data body reinjected to the LLM → **NOT stripped** (blanket strip would corrupt user content; Spec C2, caught by post_spec audit pre-implementation).
- `setup_relay.sh`: injected statusLine `__aria_cwd` (cwd gate → cache write), `used`/`model` bar values, and install-detection `cmd` → strip CR. The jq→file writer needs no change.
- `check_context_relay.sh:53` `cmd`: defensive strip (detection empirically robust to trailing CR).
- `check_secret_guard_install.sh:74-76`: display strings (cosmetic).
- check_parity boolean captures + JSON accumulators: verified `jq --argjson` tolerates `true\r` (RFC 8259 whitespace) → no change.

**Regression moat**:
- `hooks/tests/lib/crlf-shim.sh` — reusable cross-platform CRLF test framework (awk re-appends `\r\n` per line to simulate Windows native jq; covers readarray-pipe + command-subst shapes; bidirectional self-check; silent-bypass two-state assertion). Self-test 8/8.
- `hooks/tests/jq-crlf-guard.sh` — scans production scripts for unguarded jq read-consumption; allowlist (`jq -n` / `# crlf-ok` / verified-safe T3); test-phase landing (not pre-commit). Self-test 7/7, clean on 14 files.
- `standards/conventions/shell-jq-crlf-hygiene.md` — decision table + positive patterns + exceptions + #61/#131/#132 same-family list.

**post_spec audit**: challenge mode, 3-round CONVERGED (R1 2 REVISE / 2 Critical → Rev1 → R2 code-reviewer PASS + qa REVISE / 1 NEW Major → Rev2 → R3 PASS). Caught 2 load-bearing Critical pre-implementation (C1 non-vacuous bidirectional assertion for silent-bypass; C2 content-body corruption).

311 shell assertions PASS (secret-guard 225 + secret-scan 47 + crlf-shim 8 + guard 7 + setup_relay 13 + check_context_relay 3 + check_secret_guard_install 8); Linux LF zero regression. Closes Forgejo Aria #132 follow-up. Skills unchanged (34 user-facing + 7 internal).

## [1.35.0] - 2026-05-30

### Added — `emergency-hotfix-and-audit-file-scope` (#58): prod hotfix lane + audit file-scope filter

**Why** (SilkNode hotfix PR #268, prod cron 5-day silent failure): prod 紧急修复必须 lighter weight, 且 audit 应按 file scope 而非仅复杂度 Level 调节严格度。**triage** (filed v1.16.0, 现 v1.34.x, 18 minor drift): sub-item #3 (推荐 adaptive_rules) **已是 v1.34.0 默认 → 关闭**; 本 release 做剩 2 gap。

**#1 emergency hotfix lane (advisory)**:
- **state-scanner** 新 `emergency_hotfix` 规则 (priority 1.85 < quick_fix 2; **主触发 `hotfix/*` 分支**, commit `hotfix(` prefix corroborating; confidence 85% / auto_execute No) — 双写 basic-rules.md + RECOMMENDATION_RULES.md。
- **phase-a-planner**: lane 概览 + 跳 Phase A.1-A.3。
- **phase-b-developer**: **Prod-Validated commit trailer 机检 gate** — hotfix 分支跳单测 (B.2) 时机械 grep `^Prod-Validated:` 存在性; 有 → 允许 manual prod validation 替代单测; **无 → block, 回标准 lane**。存在性机检 (防"忘记留证"); 内容真实性靠 owner PR review + audit trail。
- **audit-engine / phase-c-integrator**: emergency hotfix pre_merge audit (仅 `audit.enabled` + checkpoint != off) 降级 **convergence** (不 challenge)。C.2.4 CI gate **不豁免**。
- **standards/conventions/git-commit.md §6.4**: `Prod-Validated:` 单行 trailer schema (evidence 换行用分号) + hotfix commit 格式。

**#2 audit file-scope 二次过滤**:
- **audit-engine**: mode (checkpoints/adaptive_rules) 解析**后**, 当本次变更**全部** ⊆ `audit.scope_skip_paths` 时 → `min(resolved_mode, convergence)` (challenge → convergence; off/convergence 不变)。**降级而非 skip** (issue 实证 deploy script challenge 能找到 wget HTTP 4xx 退出 0 真退化 → deploy 不能全 skip)。变更文件 audit-engine **自取** `git diff --name-only $(git merge-base HEAD <base>)` (base 可配/`symbolic-ref`, fallback 全失 → skip+warn; **merge-base 而非 `HEAD`** —— pre_merge 时 hotfix 已 commit, `diff HEAD` 会漏已提交变更); `len==0` pass-through (防 vacuous-true)。仅 audit-on 项目生效。
- **config-loader**: `audit.scope_skip_paths` 默认 `["deploy/","docs/",".forgejo/workflows/",".github/workflows/","*.md"]` (目录 startswith / 后缀 endswith)。

**post_spec audit (3-round CONVERGED)**: R1 (3/3 REVISE, 3 Critical: file-scope 数据源错配 + Prod-Validated gate 无 enforcer + DEC-6 时机) → Rev1 → R2 (2 PWW + 1 NEW Critical: `git diff HEAD` pre_merge 漏已提交变更) → Rev2 (merge-base diff) → R3 (0 new Critical)。**连续 2 轮拦截 git 数据源/ref load-bearing 缺陷**。Phase B.2 code-review PASS (0 Critical; 1 Important "B.3→B.2 单测步骤" cross-skill drift 已修)。

**测试**: Rule #6 doc-existence structural fixture 10/10 PASS (behavior-conformance advisory/prose 标 dogfood-only)。

Source Aria [#58](https://forgejo.10cg.pub/10CG/Aria/issues/58)。DEC-20260530-002。Skills 不变 (34 user-facing + 7 internal = 41)。

## [1.34.1] - 2026-05-30

### Fixed — `secret-guard` CRLF fail-closed 阻断 Windows 全部工具 (#132, P0)

**Why**: v1.33.0 新增的 `hooks/secret-guard.sh` (PreToolUse `*` matcher) 在 Windows 上 100% fail-closed，锁死整个 session。Windows native jq builds 输出 CRLF，而 `readarray -t _sg_fields < <(jq -r '...' )` 只 strip `\n` 不 strip `\r` → 4 个字段 (`tool_type`/`tool`/`command`/`file_path`) 全染尾部 CR，`tool_type` 变 `"string\r"` 通不过 `[[ "$tool_type" != "string" ]]` type 校验 → exit 2 阻断**所有**工具 (Bash/Read/Edit/Write，仅 Grep/Glob 幸免)，且 `/plugin update` + `/reload-plugins` 无法恢复。误导性报错 `tool_name is type=string (expected string)` 自相矛盾，正是 CR 污染症状。

**Fix**: `secret-guard.sh:118` jq 管道尾部加 `| tr -d '\r'`，一处剥除全部 4 字段的 CR (embedded CR 对 secret-pattern 匹配无意义)。

**Test**: `hooks/tests/secret-guard.test.sh` +6 case — 1 shim sanity (确认注入 CR 非空洞) + 3 benign 工具放行 + 2 secret 仍拦截 (确认修复不削弱拦截)。用 CRLF shim (awk 每行补 `\r\n`) 在 Linux 忠实模拟 Windows native jq；非空洞验证 nofix→exit2 (bug 复现) / fix→exit0。**225/225 PASS**。

**同源**: 与 #61 (v1.21 GBK locale) / #131 (v1.30.3 None guard) 同属 aria-plugin Windows CRLF/编码边界 bug 家族。同类低severity 站点 (`aria-doctor/check_context_relay.sh`、`aria-context-monitor/setup_relay.sh` 的 `cmd=$(jq -r ...)` 单值模式 — `$()` 同样残留尾部 CR) 留 **L2 follow-up Spec** 系统性扫描 + cross-platform CRLF 回归框架。

Closes Forgejo Aria #132。

## [1.34.0] - 2026-05-30

### Added — `ai-native-estimator` (#18): Token 轴 cycle 工作量估算 (v1 薄切片)

**Why**: aria 传统估算建立在 4-8h 人工时假设上, 在 1 Human + Claude Code 模式下失效 (同一小时 AI 可产出 1 行或 1000 行)。v1 用 **Token (AI 侧 runtime-truth)** 替代, 先做能自动测的 Token 轴, 积累 variance 数据。

**新增 skill**:
- **`ai-native-estimator`** (user-facing) — 查询 API: `forecast(spec_level)` (N≥`min_samples`(3) → median(work_metric); N<3 → uncalibrated bootstrap; cross-level 隔离) / `history()` / `velocity(window=10)`。
- **`aria-token-telemetry`** (internal) 新增 `iter_transcript_usage(path) → list[{uuid, timestamp, session_id, usage}]` (additive per-turn 迭代器; 现有 `parse_transcript_usage` 不动)。

**采集机制 — phase-d-closer D.4** (v1.1.0 → v1.2.0): 收尾末位子步自动 capture 本 cycle token 消耗到 `.aria/estimator/variance.jsonl` (advisory, 非阻塞)。cycle 粒度 watermark `{last_uuid, last_timestamp, session_id, transcript_path}`; **幂等主机制 = 空区间** (重跑无新 turn → range 空 → skip); `cycle_id = {spec_slug}-{end_uuid[:8]}` (range 末 uuid 锚, cycle 内稳定)。

**数据模型**: `work_metric = output_tokens + cache_creation_input_tokens` (cache_read 排除, 是上下文重载非"工作"); variance.jsonl 存全部四 raw 分量 (work_metric 可重算)。`wall_clock_seconds` = 被动元数据 (**calendar-elapsed ≠ effort/workload**; 不进 forecast/work_metric; null-safe)。聚类键 = `spec_level`。

**config-loader**: 注册 `ai_native_estimator.{enabled:true, min_samples:3, window:10, bootstrap_seed:{L1:30000,L2:150000,L3:500000}}`。

**测试 (Rule #6 deterministic structural substitute)**: 40 tests (21 estimator covering all 11 Success Criteria + 19 token-telemetry incl 15 零回归)。

**post_spec audit (3-round CONVERGED)**: R1 (3/3 REVISE, 3 convergent Critical: `parse_transcript_usage` 复用错配 + transcript 字段未验 + cycle_meta 来源) → Rev1 (spike-verified transcript schema: uuid/timestamp/sessionId, 无数字 turn_index) → R2 (2 PWW + 1 NEW Critical: cycle_id 幂等自相矛盾, backend 发现 + qa corroborate) → Rev2 (幂等改 watermark 空区间) → R3 (2/2 PWW, 0 new Critical, CONVERGED)。**实施前拦截 2 个 load-bearing 缺陷**。Phase B.2 code-review PASS (0 Critical/0 Important, 3 Minor 全吸收)。

**v1 defer (DEC-20260530-001)**: Attention 轴 / L1+L2 预估 / task-planner 等 5 集成 / S/M/L/XL 替代 / per-task 粒度 / usd_cost / multi-terminal 并发写。

Source aria-plugin [#18](https://forgejo.10cg.pub/10CG/aria-plugin/issues/18) (依赖 #104 `aria-token-telemetry`)。Skills 33→34 user-facing + 7 internal = 41 total。

## [1.33.0] - 2026-05-29

### Added — `aria-context-monitor` (#104): 让 AI 机读 runtime-truth context 占用

**Why**: aria 十步循环 Phase B/C 实施期, AI 频繁需"继续推进 vs 暂停"决策, 最优依据是剩余 context 容量。此前靠"感觉"判断常失准 (实证 #104: 估剩 ~23% 实际 45%, +22% 偏差 → 不必要暂停)。

**新增 2 skill**:
- **`aria-context-monitor`** (user-facing) — 消费 telemetry, 返回结构化 occupancy (used%/remaining%/window + confidence + staleness)。决策阈值建议: <70% 继续 / 70-85% 找 commit boundary / >85% 建议暂停。**只提供数据, 不自动中断**。
- **`aria-token-telemetry`** (internal, `user-invocable: false`) — 共享数据层 (复用 git-remote-helper US-012 Layer 3 先例)。`scripts/token_telemetry.py` (stdlib-only): relay cache 读 (schema_version 校验 + JSONDecodeError/OSError→unavailable 防御) + transcript JSONL usage 解析 + window 4 档 resolve。raw counts 接口独立于 window% (#18 estimator 复用基础)。

**核心机制 — statusLine relay**: Claude Code runtime 渲染 statusLine 时 pipe 含 `context_window_size`/`used_percentage`/`model.id[1m]` 的 JSON 到 stdin。`scripts/setup_relay.sh` 幂等注入 relay 行 (marker 锚点检测 + 复用 `$input` + 注入在 `input=$(cat)` 后 + atomic `$$` tmp→rename) → 写 `.aria/cache/context-window.json` → telemetry 读。无 statusLine 时建最小 reference。

**3 档 fallback**: relay_cache (high, runtime-truth) > transcript_fallback (estimate) > unavailable。**口径分离**: relay 路径填 `used_percentage` (runtime total_input/window), transcript 路径填 `used_percentage_proxy` ((input+cache_read+cache_creation)/window) — 两者不混用 (根因修复 #104 22% drift)。**window 4 档**: cached_size_reuse > config > empirical_peak > default(200K)。staleness 默认 300s (config 可覆盖)。

**集成**:
- **aria-doctor v1.1.0 → v1.2.0**: 新增 `check_context_relay()` (`scripts/check_context_relay.sh`) — relay 3 态检测 (relay-installed / statusline-no-relay / no-statusline) + jq 可用性 + advisory。read-only。
- **config-loader**: 注册 `context_monitor.{staleness_threshold_seconds: 300, window_tokens: null}` namespace (DEFAULTS.json + config-example.md 文档)。
- **phase-b/c-developer SKILL.md**: 加 "Context 占用感知 (暂停 vs 继续)" 调用点 + 阈值建议 (advisory)。

**测试 (Rule #6 deterministic structural substitute)**: internal data-layer skill 不适用 LLM AB (per `feedback_deterministic_structural_skill_rule6_substitute`)。25 deterministic tests: `test_token_telemetry.py` 15 (relay fresh/stale/corrupt/schema-mismatch/missing-used% + transcript fallback/no-usage/raw-counts + window 4 档 + staleness) + `setup_relay.test.sh` 10 (inject/custom-bar-preserve/position/run-twice-idempotent/pre-existing-marker/minimal-reference/dry-run) + 6 fixtures at `aria-plugin-benchmarks/context-monitor/`。

**Phase A/B 闭环**: TASK-001 BLOCKING pre-Phase-B gate live-verified `context_window_size` 存在 (runtime 2.1.156) → 回退条款未触发。post_spec R2 PASS_WITH_WARNINGS converged (qa+tech-lead PWW + code-reviewer PASS)。Phase B.2 code-review PASS (0 Critical / 0 Important; 4 Minor 全吸收: `_from_relay` used_percentage 一致性校验 + schema.md total_input_tokens/exceeds_200k 口径注 + setup 退出码表)。

Closes Forgejo Aria [#104](https://forgejo.10cg.pub/10CG/Aria/issues/104)。关联 aria-plugin #18 (ai-native-estimator, 复用 aria-token-telemetry, 后续 cycle)。Skills 32→33 user-facing + 6→7 internal = 40 total。

## [1.32.0] - 2026-05-28

### Changed — `aria-skills-progressive-disclosure-restructure` 4 SKILL.md restructured per Anthropic /skill-creator guidance

应 owner 请求 + 按 Anthropic 官方 `/skill-creator` skill guidance (SKILL.md <500 lines, progressive disclosure pattern), 重构 4 个 user-facing SKILL.md + 1 个 RECOMMENDATION_RULES.md。3-iteration restructure (iter-1 → iter-2 → iter-3), AB benchmark 36 runs (24+12) 验证 progressive disclosure 工作如预期。

**Final SKILL.md sizes** (original → restructured):

- `audit-engine/SKILL.md`: 627 → **341** lines (-46%)
- `phase-d-closer/SKILL.md`: 502 → **199** lines (-60%)
- `aria-dashboard/SKILL.md`: 594 → **150** lines (-75%) 🏆
- `state-scanner/SKILL.md`: 670 → **317** lines (-53%)
- `state-scanner/RECOMMENDATION_RULES.md`: 1523 → **126** lines (split to 3 sub-files)

**全部 4 SKILL.md 现 well under Anthropic 500-line guidance**, 平均缩减 58%。

**15 new references/ sub-files**:

- `audit-engine/references/`: agent-dispatch-contract.md (Forgejo #126 contract, iter-1) + pre-write-validation.md (Issue #27 change_id check, iter-1) + execution-modes.md (4-stage execution + pre_merge gate, iter-2) + report-storage.md (5-field uniqueness schema + verdict 计算, iter-2)
- `phase-d-closer/references/`: handoff-mechanics.md (§D.3 4-level trigger + multi-track latest.md, iter-1) + execution-steps.md (D.1/D.post/D.2/D.3 step-by-step, iter-3) + usage-examples.md (3 scenarios, iter-3) + progress-update-details.md (single-pass vs milestone-driven, iter-3)
- `aria-dashboard/references/`: parse-rules.md (5 parser detailed rules, iter-1) + execution-flow.md (4-step generation flow, iter-2) + html-templates.md (7 HTML fragment templates + CSS class mappings, iter-2)
- `state-scanner/references/`: layer-l-integration.md (multi-terminal design intent, iter-1) + status-field-guide.md (11 lifecycle tokens + 首段截断, iter-2) + phase-1-collectors.md (16 collector sub-stages, iter-2) + recommendation-stages.md (阶段 2/3/4 推荐决策, iter-2)
- `state-scanner/references/rules/`: basic-rules.md + advanced-rules.md + operations.md (RECOMMENDATION_RULES.md split by category, iter-1)

**Content preservation**: ~99.8% byte-identical (Δ +50 lines across ~10K = new reference file frontmatter + 1-2 line SKILL.md cross-link summaries). 内容**原文搬迁**, 不删不改, 仅文件位置变更。

**AB Benchmark verified** (36 runs total):

- **Iter-1 (24 runs vs v1.31.0 baseline)**: tokens -0.4% (parity), time +0.3% (parity), output lines -11.9% (more concise)
- **Iter-2 (12 runs vs iter-1)**: tokens -3.9% (improved!), time -0.4% (parity), output lines -12.6% (more concise)
- **Cumulative vs v1.31.0**: tokens **-4.3%**, time parity, output **-23.0%**

Per-skill iter-2 results:
- aria-dashboard (-75% SKILL.md): -6.4% tokens, -7.8% time, **-33.6% lines** 🏆 (biggest reduction = biggest gain)
- state-scanner (-53% SKILL.md): -4.5% tokens, +2.5% time, -4.5% lines
- audit-engine (-46% SKILL.md): -0.9% tokens, +3.3% time, -1.9% lines

**Pattern**: Bigger SKILL.md reduction correlates with bigger AI improvement — progressive disclosure works as Anthropic guidance predicts.

**Verification**:

- Link integrity: 0 broken `references/` links across all 4 SKILL.md
- Tests: **631/631 PASS** (incidental fix: `normalize_snapshot.py` add `age_hours` to DROP_KEYS for stability test)
- Workspace artifacts: `.aria/skill-restructure-workspace/` contains iter-1/2 snapshots + 24+12 subagent outputs + benchmark.json + review.html (gitignored, dev-local)

**Rollback boundary**: iter-1 was committed separately at aria-plugin `80b8470` (this commit's predecessor). To revert iter-2+3 alone: `git revert HEAD~..HEAD`. To revert all restructure: `git revert <80b8470 commit> + this commit`.

**Rule #6 substitute** (per `feedback_deterministic_structural_skill_rule6_substitute` precedent — deterministic structural Skill restructure, no LLM AB needed as primary verification): byte-identical content extraction + 0 broken links + 631/631 tests + AB benchmark (used as supplementary verification per owner's `/skill-creator` 官方指引 request, exceeded expected positive outcome).

**Tests**: 0 new code tests (doc-only restructure). 631/631 PASS via normalize_snapshot.py incidental fix.

## [1.31.0] - 2026-05-28

### Added — `aria-ci-backend-abstraction` CI backend 抽象层 (Sprint 2 boundary audit P0 C5+C6)

Closes boundary audit P0 items C5+C6 (`.aria/notes/2026-05-27-boundary-audit-10cg-hardcode.md`). Ships Spec [`aria-ci-backend-abstraction`](../openspec/changes/aria-ci-backend-abstraction/proposal.md) (Approved 2026-05-28 via R1 REVISE × 2 + PASS_WITH_WARNINGS × 1 → Rev1 → R2 PASS_WITH_WARNINGS × 3 unanimous CONVERGED + Rev1.1 polish, L3 baseline per `feedback_audit_convergence_patterns`).

**Source**: 2026-05-27 aria-fleet strategic memo (`.aria/notes/2026-05-27-aria-fleet-three-layer-architecture.md` §4 边界切割规则) + 2026-05-27 boundary audit memo §修复 2 — 通用层禁止 hardcode 10CG-specific 假设 (Aether 唯一 CI 平台).

**Mechanism — new `ci_backends/` package** (`aria/skills/phase-c-integrator/scripts/ci_backends/`):

- **`base.py`**: `CIBackend` ABC (4 members: `name` ClassVar + 3 abstract `probe` / `query_pr_ci` / `query_branch_in_flight` + 1 optional `precheck`) + `CIStatus` dataclass + `InFlightStatus` dataclass (with `has_runs` property)
- **`aether.py`**: `AetherBackend` full migration from pre_merge_gate.py — `probe()` + `precheck()` + query methods. Behavior byte-for-byte preserved (Hard Constraint #1). Plus `AetherQueryError` exception.
- **`github_actions.py`**: `GitHubActionsBackend` stub — `probe()` real (`gh auth status`), `query_*()` raise `NotImplementedError`. Real impl deferred to v1.32.0+ next cycle.
- **`__init__.py`**: static `BACKENDS = [AetherBackend, GitHubActionsBackend]` (Aether-first precedence locked, Hard Constraint #8) + `cached_probe` + `reset_probe_cache` helper (Option B per Hard Constraint #11).

**`pre_merge_gate.py` refactor**:

- New `DEFAULT_CONFIG`: `ci_backends: null` (auto-detect) + `no_ci_fallback: "skip_with_warning"` (renamed)
- New `_normalize_config()` + `_translate_value()` — soft alias for legacy keys (`primitive_preference` / `no_aether_fallback`) with `DeprecationWarning`. Alias normalization runs BEFORE merge with DEFAULT_CONFIG (Hard Constraint #9 sequencing).
- New `resolve_ci_backend(config)`: `ci_backends: []` = explicit disable (AC-4.5); missing/null = auto-detect; non-empty list = user-specified order.
- `compute_verdict()` signature extended (Hard Constraint #10): now returns dict with `backend_name` param.
- `gate_check()` refactored: dispatch via `backend.precheck()` + `backend.query_branch_in_flight()` + `backend.query_pr_ci()`. Query order: main in-flight FIRST then PR CI SECOND (Rev1.1 per R2 ba N-1 — matches ground truth L309-329). NIE propagation (Hard Constraint #7): stub backend `NotImplementedError` MUST propagate (abort, NOT route to `no_ci_fallback`).
- Renamed `_no_aether_output()` → `_no_ci_output()`.

**Test suite (62 total, AC-7.2 ≥27 well-exceeded)**:

- `test_pre_merge_gate.py` — 37 tests: 21 rewritten (mock collapse) + 16 new (TestGHAStubAbortNotSkip + TestAliasKeyPath + TestBothKeysPresentNewWins + TestBackendRegistry + TestNormalizeConfigSequencing + TestProbeCacheIsolation)
- `test_ci_backends.py` — 25 new tests (TestCIStatus + TestInFlightStatus + TestCIBackendABC + TestAetherBackendProbe/Query/Precheck + TestGitHubActionsBackendStub + TestRegistry)
- **62/62 PASS** + state-scanner 631/631 zero regression verified

**Documentation updates**:

- `CLAUDE.md` Rule #8 L432-444 rewritten to backend-agnostic phrasing + Hard Constraint #7 NIE-propagation explicit + backward-compat alias note
- `aria/skills/phase-c-integrator/SKILL.md` ~14 references updated + new §C.2.4.X CI Backends section (~80 lines)
- `aria/skills/config-loader/SKILL.md` config schema entries updated with alias deprecation notes
- `standards/` zero touch verified

**Rule #6 substitute** (deterministic Skill per `feedback_deterministic_structural_skill_rule6_substitute`):

`aria-plugin-benchmarks/aria-ci-backend-abstraction/README.md` — structural fixture + 5 real-machine dogfood smoke evidence + AC behavior table (15+ rows). `/skill-creator benchmark` NOT applicable — no LLM prompt variable in deterministic Python refactor.

**Out of Scope** (explicit deferrals):

- GHA backend real implementation → v1.32.0+ next cycle (~4-6h L2 Spec)
- GitLab CI / Forgejo Actions backends → aria-fleet M7+
- GitProvider ABC → aria-fleet M7+ 主线

**Convergence indicators**:

- 3-agent independent surface (R1 post_spec): `_compute_verdict` undefined signature (tech F-03 + ba a3f8c2d1 + qa F-04) — substance convergence pattern
- R2 unanimous PASS_WITH_WARNINGS: agent withdrawal + verdict improvement + 无振荡
- Rev1.1 catch 1 paper-fix (ba R2 N-1 §B.4 query order) — meta dogfood

## [1.30.3] - 2026-05-28

### Fixed — defensive None guard in `_common.py::_run` (Forgejo Aria #131)

Closes Forgejo Aria [#131](https://forgejo.10cg.pub/10CG/Aria/issues/131) (state-scanner scan.py exit 30 on Windows CJK locale, AttributeError on `out.splitlines()`). 1-file fix.

**Root cause (already fixed pre-#131)**: missing `encoding="utf-8"` in subprocess wrapper — under Windows GBK locale, `text=True` would fall back to `locale.getpreferredencoding()` and crash on UTF-8 git output (commit messages with CJK / emoji per aria-standards `git-commit.md` 双语规范). **Fixed in Forgejo aria-plugin #61 (v1.21+, 2026-05-20)**. The Aria #131 report came from a v1.20.0 install — user only needs to upgrade.

**v1.30.3 belt-and-suspenders**: codifies the str-only return contract explicitly:

- `scripts/collectors/_common.py::_run`: return changed from `(p.returncode, p.stdout, p.stderr)` to `(p.returncode, (p.stdout or ""), (p.stderr or ""))` — defensive against any future subprocess thread race that surfaces None outputs despite `capture_output=True`.
- Docstring adds "**Contract guarantee**" section documenting stdout/stderr are ALWAYS strings (possibly empty), never None — callers can safely call `.splitlines()` / `.strip()` / `.startswith()` without explicit None checks.

**Verification**: smoke test with mocked `subprocess.run` returning `stdout=None, stderr=None` confirms guard emits empty strings; full 631/631 test suite unchanged.

**Forward-compat**: the None guard is a pure-defensive no-op under normal subprocess behavior (post-#61 `encoding=utf-8` ensures stdout/stderr are always strings). It only fires if Python's subprocess implementation ever changes / has a bug / is mocked with None.

**Tests**: 631/631 PASS (no new tests; inline smoke test verified mock-None scenario).

## [1.30.2] - 2026-05-28

### Fixed — multi-terminal-coordination 3-issue bundle (sandbox blockers + RECOMMENDATION_RULES + phase-d-closer multi-track)

Closes Forgejo aria-plugin [#57](https://forgejo.10cg.pub/10CG/aria-plugin/issues/57) (sandbox zero-day double: refspec invalid + PyYAML missing) + [#56](https://forgejo.10cg.pub/10CG/aria-plugin/issues/56) (RECOMMENDATION_RULES follower 推荐缺失) + [#67](https://forgejo.10cg.pub/10CG/aria-plugin/issues/67) (phase-d-closer D.3 latest.md History mechanical check). 6-file fix (4 code + 2 doc); 631/631 tests PASS.

**#57 Finding 1 — `coordination_fetch.py` refspec invalid**:

- `scripts/collectors/coordination_fetch.py`: replaced module-level constant `_FETCH_REFSPECS = ["refs/heads/*", COORDINATION_REF]` with function `_build_fetch_refspecs(remote)` returning `[f"+refs/heads/*:refs/remotes/{remote}/*", COORDINATION_REF]`. Wildcards in refspecs require explicit `src:dst` form per git-fetch(1); the single-src form produces `fatal: invalid refspec refs/heads/*` with rc=128. Call site at `cmd = ["git", "fetch", remote, "--no-tags", *fetch_refspecs]`.
- Live verified: `coordination_fetch.success=true` (was `false`), `refs_fetched=["+refs/heads/*:refs/remotes/origin/*", "refs/aria/coordination"]`.

**#57 Finding 2 — PyYAML dependency removed**:

- `scripts/collectors/handoff.py::parse_handoff_frontmatter`: replaced `yaml.safe_load` (PyYAML) with new private helper `_parse_simple_yaml_frontmatter(raw)` — 20-line stdlib-only parser handling flat `key: value` pairs with string-typed scalars (the §2.3.1 schema requires exactly 5 such fields, no nested/list/multi-line). Supports comment lines (`#`), blank lines, surrounding-quote stripping. **No datetime coercion** (ISO timestamps stay as strings — avoids v1.22.0 datetime zero-day bug entirely).
- `scripts/collectors/handoff_multibranch.py`: removed PyYAML availability probe + `handoff_yaml_unavailable` soft_error; module docstring updated to note stdlib-only parsing.
- Live verified: 93 non-legacy tracks parsed successfully on Aria dogfood (was 0 with PyYAML probe firing).

**#56 — RECOMMENDATION_RULES.md 3 multi-terminal rules**:

- `multi_terminal_follower_detected` (priority 1.51): detects follower role via `tracks_multibranch.tracks[]` lookup — current container has no `status==active` track but other container does. Recommends `standby-observer` workflow + info on leader's track/phase. `non_blocking: false` (strong signal).
- `follower_safe_tasks_suggested` (priority 1.52, triggered by 1.51): lists non-conflict candidate tasks (local hygiene / cross-repo / carry-forward / docs+audit) + explicit anti-suggestions (no new OpenSpec in active scope / no leader-track D.3 handoff / no submodule pointer bump). `non_blocking: true`.
- `multi_terminal_handoff_dual` (priority 1.53, D.3 phase): when multi-track + leader pointer still in latest.md, recommend follower writes **separate** handoff doc (slug with follower track-id) + cross-ref to phase-d-closer SKILL.md §latest.md 维护 子步骤 1+2 mechanical.

**#67 — `phase-d-closer/SKILL.md` §latest.md 维护 restructure**:

- Original §"latest.md pointer 更新" (single-track linear succession model, 3 lines) split into 2 mechanical sub-steps:
  - **子步骤 1 (always, 不可跳过)**: History 表格 prepend 新条目 (format + position rules: committerdate desc, leader 先于 follower 同日, scope-note classification)
  - **子步骤 2 (conditional)**: Pointer 行更新 — 3-row decision table based on `snapshot.tracks_multibranch` (single-track → update / multi-track + 主线 → update / multi-track + follower → DO NOT update)
- Edge cases documented (首个 follower / rebase resolve)
- Forbidden patterns extended: ❌ multi-track follower 跳过 History prepend (实证: nexus PR #107 漏 History entry, 后开 PR #109 补救) + ❌ multi-track follower 更新 pointer 行.

**Test stability fix — `normalize_snapshot.py`** (pre-existing test brittleness exposed by #57 fix):

- Added `last_fetch_at` to `TIMESTAMP_KEYS` (was static `<missing>` pre-#57 fix when fetch always failed; now legitimately moves forward each run).
- Added `cached`, `age_seconds`, `refs_fetched` to `DROP_KEYS` (TTL-based cache metadata varies between consecutive runs: run 1 fresh / run 2 cache hit). Unique to coordination_fetch namespace, no collision risk.
- `test_two_consecutive_runs_diff_zero` now PASS (was failing because my refspec fix made fetch actually succeed, exposing the cache-vs-fresh diff that was previously masked by uniform failure).

**Backward-compat guarantee**:

- v1.22.x+ frontmatter docs: parsed identically by stdlib parser (no semantic change)
- Legacy (no-frontmatter) docs: still graceful `legacy` fallback per §2.3.4
- coordination_fetch cache file format unchanged

**Out of scope**:

- PyYAML install hook / dependency declaration (Option A from #57 proposal): not needed since Option B (stdlib parser) eliminates the dependency entirely
- One-shot backfill of historical legacy docs with retrofitted frontmatter: deferred (collector gracefully handles legacy via `legacy: true` flag)

**Rule #6 substitute**: code changes covered by unit tests (`test_p1_layer_h.py` 4 frontmatter parse tests + 631/631 full suite); doc changes (RECOMMENDATION_RULES.md + phase-d-closer SKILL.md) follow `feedback_deterministic_structural_skill_rule6_substitute` precedent (deterministic structural Skill, no LLM AB needed).

**Tests**: 631/631 PASS (no new tests added — existing test_p1_layer_h.py coverage for parse_handoff_frontmatter sufficient; smoke-test inline verification done during fix).

## [1.30.1] - 2026-05-28

### Fixed — dashboard parser + audit-engine Agent dispatch contract (2-bug bundle)

Closes Forgejo Aria [#125](https://forgejo.10cg.pub/10CG/Aria/issues/125) (dashboard AB benchmark parser outdated) + [#126](https://forgejo.10cg.pub/10CG/Aria/issues/126) (audit reports missing YAML frontmatter — 42/105 invisible to dashboard parser). 3-file doc-only fix.

**#125 — dashboard AB benchmark parser dual-format**:

- `aria/skills/aria-dashboard/SKILL.md` §Step 1.5 + §5 parse-benchmark: parser 路径优先级改为 `benchmark.json` (新格式, /skill-creator 标准产出 since 2026-05-13) → `summary.yaml` (旧格式, 向后兼容). Glob 命中合并按目录名日期排序取最新。
- `aria/skills/aria-dashboard/references/data-schema.md` §5: 新格式 schema 完整记录 (metadata / configurations / runs[] / delta / live_verify / regression / notes) + 字段映射表 (metadata.timestamp[:10]→date, runs[?config in {post-fix, with_skill}].pass_rate→with_skill_pass_rate, delta.pass_rate→delta_pass_rate, delta.verdict→verdict). Verdict 阈值 fallback (≥0.5 STRONG_POSITIVE_DELTA / ≥0.2 POSITIVE_DELTA / ≥-0.05 NEUTRAL / <-0.05 NEGATIVE_DELTA) 当 `delta.verdict` 缺失时。
- **Source incident**: 2026-05-27 aria-dashboard dogfood (Aria 项目首次 generate dashboard), parser glob `*/summary.yaml` 在新格式 dir 命中为空 → fallback 到 2026-04-09 summary.yaml (1 skill +0.82 delta, 几乎一个月前), 跨项目 dogfood 时给 owner 误导印象 "benchmark 一个月没跑了"。

**#126 — audit-engine Agent dispatch contract + dashboard fallback parser**:

- `aria/skills/audit-engine/SKILL.md` §审计报告生成 新增 `Agent dispatch contract: 强制 frontmatter 输出` 子节: dispatched agent prompt **必须** 嵌入完整 frontmatter template (8 字段: checkpoint/mode/rounds/converged/oscillation/overridden_by_user/degraded/verdict/timestamp/context/agents), 原文嵌入不得简化. Phase Skills (a-planner / b-developer / c-integrator / d-closer) 调用 audit-engine 时, 由 audit-engine 自身负责注入指令, 调用方传 checkpoint/mode/context/agent_role 即可。
- `aria/skills/aria-dashboard/SKILL.md` §4 parse-audit: 加 markdown-header fallback (frontmatter 缺失时扫描前 30 行 `**Verdict**:` / `**Date**:` / `**Round**:` / `**Mode**:` / `**Checkpoint**:` / `**Converged**:` markdown header pattern; 字段未匹配时填 null; checkpoint 缺失时从文件名前缀 fallback 如 `post_spec-R1-...md` → `post_spec`; rounds 缺失时从文件名 `R{N}` 段 fallback; agents 缺失时从文件名 `-{agent_role}.md` 后缀 fallback; timestamp 缺失时退回 file mtime). 显式标记 `_source: "frontmatter" | "markdown_fallback" | "filename_fallback"` 供 UI 加 badge 提示数据完整度。
- **Source incident**: 2026-05-27 aria-dashboard dogfood: 105 audit reports 中 63 (60%) 有 frontmatter, **42 (40%) 无 frontmatter**. 更严重: v1.29.0 flip Phase A.2 用 Agent 工具触发的 6 个 audit (4 R1 + 2 R2) 全部无 frontmatter, dashboard 显示 "63 reports" 但实际 105, 最近 5 个 audit timestamp 反而几周前 (mtime 排序 fallback 异常)。supply-side (audit-engine prompt template) + consumer-side (dashboard fallback) 双向加固。

**Backward-compat guarantee**:

- 旧格式 summary.yaml 与新格式 benchmark.json 并存时, dashboard 跨格式 glob 合并, 取最新日期 (无 silent skip);
- 旧报告 (42 个无 frontmatter) 通过 markdown-header fallback 兜底可见, 字段不全用 null + filename 推断 + mtime 标记;
- 新报告 (2026-05-28+) 由 audit-engine 强制 frontmatter, fallback 主要服务历史报告。

**Out of scope**:

- One-shot backfill 历史 42 个无 frontmatter audit reports 写入 frontmatter (Issue #126 §Proposal Option C) — 推迟到独立 follow-up, 因 fallback 已兜底可见。
- audit-engine 自身脚本化 prompt template injection (当前依赖 audit-engine SKILL.md prose contract, 由 Claude Code 解读后注入 agent prompt) — 进一步 mechanize 是 v1.31+ 主线。

**Rule #6 substitute** (per `feedback_deterministic_structural_skill_rule6_substitute` precedent — deterministic structural Skill, no LLM AB needed): 2 bug 的 root-cause analysis + Issue #125/#126 dogfood evidence (105 reports / 63-with-frontmatter / 42-without count) + fix 后 SKILL.md prose contract direct 验证 (no test code, doc-only fix).

**Tests**: 0 new tests — 3-file doc-only fix (SKILL.md + references), no script logic changed.

## [1.30.0] - 2026-05-27

### Added — `aria-forgejo-hosts-parameterization` universal-layer Forgejo host config (env + .aria/config.json)

Closes boundary audit P0 items C1+C2+C3+C4 (`.aria/notes/2026-05-27-boundary-audit-10cg-hardcode.md`). Ships Spec [`aria-forgejo-hosts-parameterization`](../openspec/changes/aria-forgejo-hosts-parameterization/proposal.md) (Approved 2026-05-27 via R1 REVISE × 3 → Rev1 → R2 PASS_WITH_WARNINGS × 3 unanimous + Rev1.1 W-1 polish, Level 2 baseline per `feedback_audit_convergence_patterns`).

**Source**: 2026-05-27 aria-fleet strategic memo (`.aria/notes/2026-05-27-aria-fleet-three-layer-architecture.md` §4 边界切割规则) — 通用层禁止 hardcode 10CG-specific 值 (per aria-fleet DEC D2). 4 处 hardcode 阻碍 aria-plugin cross-org 复用,本 minor 修。

**Mechanism**:

- **New canonical resolver** `aria/skills/state-scanner/scripts/collectors/_common.py::resolve_forgejo_hosts(project_root)` — 3-layer precedence: `ARIA_FORGEJO_HOSTS` env (comma-separated) > `.aria/config.json` `state_scanner.issue_scan.platform_hostnames.forgejo` > legacy fallback `("forgejo.10cg.pub",)`. Used by all forgejo-aware collectors.
- **forgejo_config.py**: removed module-level `_KNOWN_FORGEJO_HOSTS` constant (architectural fix per R1 ba M-2: module-level execution can't access `project_root`). `_detect_forgejo_host()` signature changed to accept `known_hosts` param (injected by `collect_forgejo_config(project_root)`).
- **issue_scan.py `_load_config()`**: env override applied AS FINAL LAYER (after config.json merge, per Rev1.1 fix R2 ba W-1 / qa R2 minor — pre-merge placement would let merge loop silently overwrite env). Restructured to drop early-return so env override fires regardless of whether `.aria/config.json` exists.
- **issue_scan.py `_detect_platform()` Level 3**: removed `forgejo.10cg.pub` URL substring heuristic (L198) — eliminates dual-codepath drift risk; Level 2 `platform_hostnames` map is sole authority for forgejo detection. github.com Level 3 fallback retained (single universal host, not org-specific).
- **DEFAULTS.json**: `forgejo.10cg.pub` retained as legacy backward-compat fallback (DEC D2 compliance: D2 禁止**新增** hardcode, legacy fallback under parameterized wrapper allowed with deprecation roadmap M7+).

**Backward compat guarantee**: zero behavior change for existing installs without explicit env or config override — `forgejo.10cg.pub` still detected via DEFAULTS.json fallback path.

**Edge case handling**:

- `ARIA_FORGEJO_HOSTS=""` / `"   "` (empty/whitespace) → fall through to config/default (NOT silently disable)
- `.aria/config.json` `forgejo: []` (empty list) → fall through to default (avoid footgun)
- Duplicate hosts preserved (callers idempotent)

**Backward-compat config layer order** (highest precedence first): env > config.json > DEFAULT_CONFIG (Python) ≡ DEFAULTS.json (file).

**Tests**: 27 new unit tests (16 in `tests/test_forgejo_config.py` + 11 in `tests/test_issue_scan_helpers.py`); 631/631 full state-scanner suite PASS unchanged. Dual-path dogfood smoke verified: default path detects `forgejo.10cg.pub`, env override path with `ARIA_FORGEJO_HOSTS=alt.example.com` correctly returns `forgejo_remote_detected: false` (legacy host no longer in known_hosts).

**Rule #6 substitute** (per `feedback_deterministic_structural_skill_rule6_substitute` — deterministic structural Skill, no LLM AB): structural fixture at `aria-plugin-benchmarks/forgejo-hosts-parameterization/README.md` (4 hardcode 删/改 map + 12 AC behavior 表 + edge case cheatsheet + dogfood smoke evidence).

**Out of scope** (defer to Sprint 2+): C5+C6 CI backend abstraction (`pre_merge_gate.py`); C7 standards SSH URL; C8 aria-orchestrator PATH; Feishu 通知抽象; Git provider ABC (M7+ aria-fleet 主线).

## [1.28.0] - 2026-05-24

### Added — `aria-submodule-pointer-regression-gate` Phase C.2.4.5 (B+) hardened pre-merge gate (warn-only mode)

Closes Forgejo Aria [#124](https://forgejo.10cg.pub/10CG/Aria/issues/124). Ships Spec [`aria-submodule-pointer-regression-gate`](../openspec/changes/aria-submodule-pointer-regression-gate/proposal.md) (Approved 2026-05-24 via R1+R2 4-agent post_spec audit CONVERGED 3/3 unanimous + 0 new Critical).

**Source incident**: 2026-05-23 PR #123 in `10CG/Aria` rebased against master, conflicted on submodule `aria` pointer. Operator ran `git checkout origin/master -- aria` without a fresh `git fetch` in the same shell session — local `origin/master` ref was stale → staged pointer was old SHA → merge silently reverted 4 dev-claude2 commits (aria-plugin v1.24.1 + atomicity-guard + v1.25.0 + v1.26.0). Caught by post-merge audit + fast-forward fix `a8e0096` in ~10 min. Mechanical gate eliminates this failure mode.

**Mechanism** in `aria/skills/phase-c-integrator/SKILL.md §C.2.4.5` (new sub-step):

- **Hook point**: BETWEEN existing §C.2.4 (Rule #8 `aether ci status` gate) AND existing §C.2.5 (Multi-Remote Push). NO existing section renumbered — minimal-cascade insertion.
- **Pre-merge**: invoked BEFORE branch-manager merge API call, AFTER §C.2.4 CI gate passes.
- **Step 1 — fail-loud fetch**: `git fetch origin` with bounded retries (1s/2s/4s × 3). Exit-code-only abort (NO grep of success patterns — too fragile). On all 3 attempts failing → terminal block exit 2.
- **Step 2 — refspec assertion**: BEFORE/AFTER `git rev-parse origin/master` comparison. If origin/master moved non-ancestor (force-push history rewrite) → block exit 3 with operator confirm.
- **Step 3 — per-submodule loop**: enumerate from `.gitmodules`; per-submodule `git fetch` + `git ls-tree` + 双向 `merge-base --is-ancestor` to classify {PASS forward / REGRESSION / DIVERGENT}; nil-SHA (first-time submodule) handled as PASS+INFO; no-change handled trivially.

**Override mechanism** (per-PR explicit, NOT sticky config — mirrors Rule #7 `secret-leak-ok-explicit` philosophy):

- **Commit trailer** `Submodule-Rollback: <sub> <old>(→|->)<new> reason=<...>` — accepts both Unicode `→` and ASCII `->` (LANG=C/POSIX safety). SHA normalization via `git rev-parse` resolves short SHAs (≥7 chars). Mismatched SHAs rejected.
- **PR label** `submodule-rollback-approved` — settable only by repo maintainers via Forgejo API. On API failure, gate falls through to next check (no-label conservative).

**Two-phase rollout** (mirrors Rule #8 cadence):

- **v1.28.0** (this release): `mode=warn` default. Detection + logs `WOULD-BLOCK` to `metrics/submodule-gate-warns.jsonl`; does NOT refuse merge. 14-day observation window for ecosystem FP feedback. Minimum-observation guard ≥3 gate executions before flip.
- **v1.29.0** (planned, 14d hard date after v1.28.0 ship OR FP <2% over 20+ WOULD-BLOCK events): `mode=block` default. Refuses merge with exit 1.

**Telemetry** (JSONL race-safe via kernel atomic write < PIPE_BUF):

- `aria/metrics/submodule-gate-warns.jsonl` — WOULD-BLOCK events (warn mode) + `human_reviewed_as_fp` field
- `aria/metrics/submodule-gate-blocks.jsonl` — BLOCK events (block mode, post v1.29.0)
- `aria/metrics/submodule-gate-overrides.jsonl` — override usage (trailer or label)
- `aria/metrics/submodule-gate-misses.jsonl` — tripwire detections (post-merge regressions that escaped gate)

**Replay tests**: 13 assertions across 10 scenarios in `aria/skills/phase-c-integrator/tests/test_submodule_gate.sh`. All PASS at ship time:
1. Happy path forward bump
2. Pure regression (block mode + warn mode)
3. Divergent history
4. Stale-ref fetch recovery (clean + fetch failure)
5. Legitimate revert with trailer override (valid + mismatched)
6. No-change
7. First-time submodule (CRITICAL — qa R1 TEST GAP closed by Rev1)
8. Submodule removed from feature
9. Concurrent force-push race (deterministic pre-stage)
10. Detached HEAD submodule (Rev1 NEW)

**Tripwire** (post-merge mechanical detection of (B+) gate misses):

- Workflow: `.forgejo/workflows/submodule-gate-tripwire.yml` in `10CG/Aria` main repo (NOT `aria/cron/` in aria-plugin)
- v1.28.0: `on: workflow_dispatch` only (manual trigger for verification)
- v1.29.0: switch to weekly `on: schedule` cron (Sundays 04:00 UTC)
- On miss detected: append to `metrics/submodule-gate-misses.jsonl` + file Forgejo issue with `gate-tripwire-count` label
- Cron always writes `last_run_timestamp` (outage detection per R1 qa M-qa-3)

**Auto-promote (A) post-merge backward-move detector** (Spec §Risks codified pre-commitment): if any of (a) regression escapes (B+) within 12 months OR 100 merges, (b) (B+) fetch-failure incident manifests in audit logs, (c) non-PR-flow regression observed → ship (A) without re-brainstorm. Counter mechanism: mechanical `aria/metrics/submodule-gate-misses.jsonl` + monthly review by simonfishgit.

**Companion convention doc**: `standards/conventions/submodule-pointer-hygiene.md` v1.0.0 (zero-code, NOT numbered CLAUDE.md Rule — convention SOT lives in `standards/conventions/`).

**Rule #6 structural substitute**: `aria-plugin-benchmarks/submodule-gate/README.md` documents 10-scenario fixtures + dogfood evidence + atomicity guard. NOT `/skill-creator` LLM AB (wrong instrument for deterministic git plumbing) per `feedback_deterministic_structural_skill_rule6_substitute`.

**Brainstorm history** (DEC-20260524-002 + R1+R2+R3 audit trajectory):

- Brainstorm R1: 4 agents discuss 3 candidates (A post-merge / B pre-merge / C rebase hook); B unanimous accept, C unanimous REJECT as code (BLOCKER: no git hook injection point for `git checkout -- <path>` in interactive rebase)
- R2: tech-lead concedes A+B → B only (fail-loud fetch hardening closes 80% stale-ref gap); code-reviewer concedes B only → A+B (disjoint failure modes: post-merge reads tree-embedded SHAs immutable vs pre-merge reads mutable refs); ai-engineer (neutral 3rd) proposes unified anchor (B+) hardened + measured tripwire
- R3: 4/4 ACCEPT_R3 unanimous validate ai-engineer anchor + 3 Q-NEW MINOR (all spec-resolvable)
- post_spec R1: 4 agents, 4 Critical + 19 Important + 20 Minor (all addressed in Rev1)
- post_spec R2: 3 agents, **CONVERGED 3/3 unanimous + 0 new Critical** + 11 cosmetic Minors (batch-fixed Phase B.1)

**Risk class**: Backward-compatible per Aria 向后兼容 principle — v1.28.0 ships warn-only, gives ecosystem 14d to surface false positives before v1.29.0 block flip.

### Added — Convention doc + tripwire workflow + Rule #6 substitute

- NEW file `standards/conventions/submodule-pointer-hygiene.md` (v1.0.0) — 4 conventions (always fetch / no stale-ref checkout / use override for legitimate rollback / sequenced multi-repo gitlink bump)
- NEW file `.forgejo/workflows/submodule-gate-tripwire.yml` (draft, workflow_dispatch only in v1.28.0)
- NEW dir `aria/metrics/` + `.gitkeep` (telemetry append-only JSONL files added to `.gitignore` via file-extension-specific pattern `metrics/*.json` / `metrics/*.jsonl`)
- NEW dir `aria-plugin-benchmarks/submodule-gate/` with structural fixture README
- NEW helper `aria/skills/phase-c-integrator/scripts/submodule_gate.sh` (Bash, stdlib + git only, ~330 LOC)
- NEW test `aria/skills/phase-c-integrator/tests/test_submodule_gate.sh` (10 scenarios, 13 assertions, ~440 LOC)

### Updated

- `aria/skills/phase-c-integrator/SKILL.md`: added §C.2.4.5 section detail (~180 lines) + config table row + overview workflow block + minor §C.2.4 cross-ref
- `CLAUDE.md` 信息地图: added Submodule pointer 卫生 row (NOT numbered Rule)

### Migration

- **Backward-compatible**: existing PR workflows unaffected (warn-only mode). `mode=off` config escape hatch available for emergency bypass.
- **v1.29.0 flip preparation**: monitor `metrics/submodule-gate-warns.jsonl` during 14d window; file `submodule-rollback-approved` PR label + commit trailer practices for any deliberate rollback workflow.
- **Multi-terminal Layer L claim** (`refs/aria/coordination`): Phase B claimed `aria/skills/phase-c-integrator/SKILL.md` via Layer L for safe parallel editing.

## [1.27.0] - 2026-05-24

### Added — O8 closure: aria-doctor `--self-test` + `--help` user-facing flags (skill v1.0.0 → v1.1.0)

Closes v1.24.0 roadmap item O8 (per [Track D handoff §6](../docs/handoff/2026-05-23-aria-secret-guard-plugin-default-shipped.md) → roadmap burndown §6).

**New script flags** in `aria/skills/aria-doctor/scripts/check_secret_guard_install.sh`:

#### `--self-test`

Wraps the existing 8 unit tests (which previously required developers to directly invoke `aria/skills/aria-doctor/tests/check_secret_guard_install.test.sh`) with a user-facing diagnostic harness:

1. **Environment diagnostics** — bash / jq / python3 versions + hard-dep check (fails fast if jq missing)
2. **Live env check** — invokes the script itself on current `$CLAUDE_PROJECT_DIR` + derived plugin root, displays state + sub_flags + advisory excerpt
3. **Unit tests** — runs all 8 cases covering 5 primary states + 2 sub-flags + banner-missing edge
4. **Summary verdict** — `ALL PASS ✓` (exit 0) / `FAILURES detected ✗` (exit 1) / `test file not found` (exit 2, indicates plugin layout drift)

Usage:
```bash
bash ${CLAUDE_PLUGIN_ROOT}/skills/aria-doctor/scripts/check_secret_guard_install.sh --self-test
```

Recommended for:
- Post-install verification (after `aria-plugin` upgrade)
- Pre-bug-report sanity check
- CI canary monitoring (`aria-doctor` health in pipeline)
- Manual diagnostic when secret-guard behaves unexpectedly

#### `--help` / `-h`

Prints Usage block extracted from script header. Documents both check mode (positional `[PROJECT_DIR] [PLUGIN_ROOT]` with JSON output) and self-test/help flags. Useful for discovery + onboarding.

### Backward compatibility

- **Positional single-check mode unchanged** — `bash check_secret_guard_install.sh [PROJECT_DIR] [PLUGIN_ROOT]` still returns single-line JSON identical to v1.26.0
- aria-doctor skill schema (5 states + 2 sub-flags + advisory) unchanged — atomicity guard contract preserved
- Unknown flag (`--bogus`) rejected with exit 2 + helpful pointer to `--help` (no silent fall-through to positional parsing that might confuse with absent positional args)

### Test counts (unchanged)

- secret-guard.test.sh: 219/219 PASS
- secret-scan.test.sh: 44/44 PASS
- check_secret_guard_install.test.sh: 8/8 PASS (direct invocation)
- check_secret_guard_install.sh --self-test: 8/8 PASS + env diagnostics + live env check
- **Total: 271/271 PASS** (no test added; --self-test is a runner wrapper not new test cases)

### Why MINOR (not PATCH)

New user-facing script API (`--self-test` and `--help` flags). Although the underlying schema + check logic unchanged, adding user-callable subcommands is a feature addition consumer scripts may rely on. Per Aria SemVer convention.

### Companion changes

- `aria/skills/aria-doctor/SKILL.md` v1.0.0 → v1.1.0:
  - §Usage table: added `--self-test` and `--help` flag rows
  - §Tests: new "User-facing self-test (v1.27.0+)" subsection with usage example + recommended scenarios
  - §Version history: 1.1.0 entry

### NOT addressed in this release

- aria-doctor self-test cross-project verification (would require running it ON SilkNode / Aether / etc. installations) — deferred to O1 SilkNode P2.5 dogfood (parallel track)
- Static analysis / schema validation that the script itself emits valid JSON for all states — captured by existing 8 unit tests, no new test added

### Refs

- Roadmap item O8: `docs/handoff/2026-05-23-aria-secret-guard-roadmap-burndown.md` §6
- v1.26.0 predecessor: aria-plugin PR #62 SHA `8578609`
- SKILL.md companion: `aria/skills/aria-doctor/SKILL.md` v1.0.0 → v1.1.0

## [1.26.0] - 2026-05-23

### Performance — O3 closure: hook perf optimization (~5× cold-start, ~4× warm-path)

Closes v1.24.0 roadmap item O3. Reclaims the original 100ms performance budget that was relaxed to 400/150ms in v1.24.0 post-dogfood after empirical measurement found 337ms p95 on Bash path.

**Two structural changes** to `aria/hooks/secret-guard.sh`:

#### (1) Consolidated entry jq call

Before: 3 separate `printf '%s' "$input" | jq -r '...'` subshell invocations (type check + tool_name extract + per-branch command/file_path extract).

After: 1 `readarray -t < <(jq -r '...')` call extracting all 4 fields at entry. Per-line readarray (not `IFS=$'\t' read` with `@tsv`) preserves empty fields — tab is whitespace IFS, consecutive tabs collapse.

#### (2) Bash builtin `=~` regex in risky_patterns sweep

Before: `echo "$command" | grep -qE "$pat"` × ~100 patterns = ~100 subprocess forks per invocation.

After: `[[ "$command" =~ $pat ]]` — bash builtin, no fork. POSIX ERE compatible (no regex changes needed).

### Performance results (empirical, n=30 samples post-warmup)

| Path | v1.24.0 | v1.26.0 | Δ |
|------|---------|---------|---|
| Cold start (fresh shell) | 600-1400ms | **59-68ms** | -90% to -95% |
| Bash matcher warm p95 | 337ms | **76ms** | **-77%** |
| Read/Edit warm p95 | ~102ms | **41ms** | -60% |

**All paths comfortably under the original 100ms performance budget**.

### Verification

- secret-guard.test.sh: **219/219 PASS** (unchanged)
- secret-scan.test.sh: 44/44 PASS (unchanged)
- aria-doctor: 8/8 PASS (unchanged)
- **Total: 271/271 PASS** — zero behavior change, pure performance refactor
- Cold-start via `env -i HOME=$HOME PATH=$PATH bash` to defeat process cache

### Why MINOR (not PATCH)

Pure performance refactor of two hot code paths in security-relevant hook. Reclaims documented performance budget. Per Aria SemVer convention, structural hook refactor with measurable consumer-visible impact = MINOR+.

### NOT addressed in this release (deferred)

The remaining ~30 pre-loop `echo "$command" | grep -qE` filter checks (lines ~167, 243-335 — guard:ack detection, filter detection like jq/grep/sed/cut/awk, redirect detection) were NOT converted. They contribute ~30 × ~3ms ≈ 90ms of remaining overhead. v1.26.0 already hits budget; converting is deferred as low-priority polish (potential v1.27.x).

### Refs

- Roadmap item O3: `docs/handoff/2026-05-23-aria-secret-guard-plugin-default-shipped.md` §6
- v1.24.0 dogfood F1 finding: `openspec/archive/2026-05-23-aria-secret-guard-plugin-default/smoke-evidence.md` §1
- Performance budget originally set: v1.24.0 proposal.md §Impact (relaxed to 400/150ms post-empirical; this release reclaims original 100ms)

## [1.25.0] - 2026-05-23

### Added — O4 closure: Bash matcher regex extension for local `<reader> <key-file>` (closes v1.24.0 known-limit (c))

Closes v1.24.0 CHANGELOG known-limit (c) (F2 from TASK-007 dogfood 2026-05-23).

**Coverage extension** at `aria/hooks/secret-guard.sh` Bash branch `risky_patterns` array (1 new regex line at L369):

```
(cat|head|tail|less|more|strings|hexdump|od|xxd)[[:space:]]+[^|]*(id_rsa|id_ed25519|id_ecdsa|\.pem|\.key|\.p12|\.pfx|\.jks|\.gpg|\.age|\.tfstate|/\.aws/(credentials|config)|/\.kube/config|/kubeconfig)(\b|/|$|[[:space:]])
```

Previously these `<reader> <key-file>` patterns were ONLY blocked by:
- the SSH-wrapped variant (`ssh ... cat id_rsa`) at L398 of secret-guard.sh, AND
- the Read|Edit|Write|MultiEdit matcher file_path scan at L153

Now plain Bash invocations are also blocked, achieving **Bash↔Read matcher parity**.

**Pattern list** intentionally mirrors the Read|Edit file_path regex (line 153 of secret-guard.sh):
- SSH keys: `id_rsa`, `id_ed25519`, `id_ecdsa`
- PEM/key files: `*.pem`, `*.key`
- PKCS-12 / JKS: `*.p12`, `*.pfx`, `*.jks`
- GPG / age: `*.gpg`, `*.age`
- Terraform state: `*.tfstate`
- Cloud configs: `/.aws/credentials`, `/.aws/config`, `/.kube/config`, `/kubeconfig`

**Test coverage** (`aria/hooks/tests/secret-guard.test.sh`, +6 positive + 2 negative cases):

Positive (newly blocking, was allow per known-limit (c)):
- `cat ~/.ssh/id_rsa via Bash blocked` → exit 2
- `head /etc/ssl/private/foo.key blocked` → exit 2
- `tail /home/u/keys/cert.pem blocked` → exit 2
- `less /home/u/.ssh/id_ed25519 blocked` → exit 2
- `cat /home/u/.aws/credentials blocked` → exit 2
- `strings /tmp/cert.p12 blocked` → exit 2

Negative (regex must NOT over-trigger):
- `cat foo.keyfile.txt NOT blocked` → exit 0 (word boundary guards against `.key` matching inside `keyfile`)
- `cat README.md NOT blocked` → exit 0 (plain doc file)

Companion preserved:
- `Read id_rsa correctly blocked` → exit 2 (parity confirmation, Read matcher unchanged)

**Test counts post-fix**:
- secret-guard.test.sh: 214 → **219 PASS** (+5 net = +6 positive + 2 negative − 3 previous known-limit allow cases)
- secret-scan.test.sh: 44/44 unchanged
- aria-doctor: 8/8 unchanged
- **Total: 271/271 PASS**

### Notes

- v1.24.0 CHANGELOG `[1.24.0]` "Known limitations" item (c) remains in historical record (do not delete) but is now resolved as of v1.25.0; future projects encountering the cited workarounds should upgrade to v1.25.0+.
- Bash matcher coverage gap was discovered in v1.24.0 Aria-self dogfood (TASK-007 F2 finding), labeled-test pinned in v1.24.2 (qa M N2 closure), structurally closed in this v1.25.0 release per roadmap O4.
- Why MINOR (not PATCH): adds new detection patterns to risky_patterns regex (extends matcher coverage = new functional capability for security-relevant hook).

### Refs

- v1.24.0 dogfood discovery: `openspec/archive/2026-05-23-aria-secret-guard-plugin-default/smoke-evidence.md` §1 F2
- v1.24.2 labeled tests (predecessor): aria-plugin PR #60 SHA `0530db4`
- Roadmap item: O4 from `docs/handoff/2026-05-23-aria-secret-guard-plugin-default-shipped.md` §6

## [1.24.2] - 2026-05-23

### Fixed — O5 minor cleanup from v1.24.0 post_implementation R1 audit

Closes 4 of 5 actionable minor findings from
`.aria/audit-reports/post_implementation-R1-2026-05-23-aria-secret-guard-plugin-default-orchestrator.md`:

#### (a) backend-architect M2 — `python3` runtime dependency guard

`aria/skills/aria-doctor/scripts/check_secret_guard_install.sh::json_escape()` previously assumed `python3` unconditionally. On minimal containers lacking python3, the helper would silently produce empty advisory fields in the JSON output (other fields still ran through other code paths, leaving an inconsistent corrupt JSON).

**Fix**: prefer python3 → fall back to `jq -Rs .` (jq is already a required dep used by `settings_corrupted` check) → hard-error if neither available (loud failure, never silent corruption).

#### (b) qa M N2 — F2 known-limit (c) labeled regression tests

v1.24.0 CHANGELOG documents known-limit (c): Bash matcher does NOT catch local `cat | head | tail | less | more <key-file>` for SSH/PEM/PKCS-12 keys. Until v1.24.0, no test pinned this documented behavior — any future "fix" that accidentally blocks these patterns would ship without forcing the author to update CHANGELOG.

**Fix**: 4 new test cases in `aria/hooks/tests/secret-guard.test.sh`:
- `bash_case "known-limit(c): cat ~/.ssh/id_rsa via Bash" 0`
- `bash_case "known-limit(c): head /etc/ssl/private/foo.key" 0`
- `bash_case "known-limit(c): tail /home/u/keys/cert.pem" 0`
- `read_case "known-limit(c) companion: Read id_rsa correctly blocked" 2` (proves the gap is Bash-matcher-specific, not a general hook gap)

Test counts: secret-guard.test.sh **210 → 214 PASS** (+4 known-limit cases); secret-scan.test.sh **44/44** unchanged; aria-doctor **8/8** unchanged. Total: **266/266 PASS** post-fix.

#### (c) knowledge M N1 — `<date>` placeholder resolution in SKILL.md

`aria/skills/aria-doctor/SKILL.md` L17 + L190 had `openspec/archive/<date>-aria-secret-guard-plugin-default` placeholders left over from pre-archive Spec lifecycle. Resolved to `2026-05-23-aria-secret-guard-plugin-default` (the actual TASK-015 archive date).

#### (d) knowledge M N2 — CHANGELOG "3 new entries" wording clarification

v1.24.0 `[1.24.0]` "Hook registration ... 3 new entries" was ambiguous (PreToolUse array totals 3 entries including pre-existing handoff-location-guard, but the secret-guard additions are 2 PreToolUse + 1 PostToolUse). Reworded to: "+2 PreToolUse entries + 1 PostToolUse entry = 3 new entries; pre-existing handoff-location-guard PreToolUse retained".

### Not fixed in this patch (deferred)

- `knowledge M N1 (b)`: same `<date>` placeholder also exists in **standards/conventions/secret-hygiene.md §10** version-history entry — addressed in companion standards direct-master-commit (not part of this PR).
- `backend-architect M3`: atomicity-guard.md bidirectional regex forbid — addressed in Aria-main direct-master-commit (sibling).
- `knowledge M N2 (cosmetic-only items)`: tech-lead M1 VERSION line length / code-reviewer M2 internal accounting drift / qa M N1 timing variance investigation / backend-architect M1 by-design — defer per audit categorization.

### Refs

- Source audit: `.aria/audit-reports/post_implementation-R1-2026-05-23-aria-secret-guard-plugin-default-orchestrator.md`
- Roadmap item: O5 from `docs/handoff/2026-05-23-aria-secret-guard-plugin-default-shipped.md` §6

## [1.24.1] - 2026-05-23

### Fixed — GitHub Secret Scanning push protection allowlist (O6 from v1.24.0 roadmap)

Adds `.github/secret_scanning.yml` with `paths-ignore` for hook regression test files:

- `hooks/tests/secret-guard.test.sh`
- `hooks/tests/secret-scan.test.sh`

**Why**: These test files intentionally contain realistic-looking token patterns (sk_live_/ghp_/sk-silk-/Slack webhook URL/Postgres connection strings) to verify that `secret-scan.sh` + `secret-guard.sh` regex patterns correctly catch them. GitHub's secret scanning push protection cannot distinguish test fixtures from real tokens, so v1.24.0's initial GitHub push was blocked by 5+ `unblock-secret` URLs requiring per-fixture owner action.

**Result**: structural one-time config replaces per-push owner unblock-URL clicking + per-fixture sanitization workarounds. Production hook code, skill code, and documentation are NOT excluded — they should never contain real or fixture secrets. Per memory `feedback_github_secret_scanning_push_range_blocks_history` (recorded during v1.24.0 ship as the experience that motivated this fix).

### Fixed — plugin.json / marketplace.json description Skills count typo

Description fields updated `31个 Skills` → `32个 Skills` to match actual count after v1.24.0 added the `aria-doctor` skill (v1.0.0). README.md / VERSION already had the correct `32` count; this aligns the manifest descriptions. No behavior change.

### Refs

- Source incident: 2026-05-23 v1.24.0 GitHub push block ([handoff §3 risks table](../docs/handoff/2026-05-23-aria-secret-guard-plugin-default-shipped.md))
- Memory: `feedback_github_secret_scanning_push_range_blocks_history`
- Roadmap item: O6 from `openspec/archive/2026-05-23-aria-secret-guard-plugin-default/` v1.24.1+ list

## [1.24.0] - 2026-05-23

### Added — plugin-default secret-guard + secret-scan hooks (Layer 2 mechanical enforcement of Rule #7)

Spec `aria-secret-guard-plugin-default` (Forgejo Aria [#84](https://forgejo.10cg.pub/10CG/Aria/issues/84) + [#107](https://forgejo.10cg.pub/10CG/Aria/issues/107), parent decision [`.aria/decisions/2026-05-20-secret-rotation-during-m5-deploy.md §5`](../.aria/decisions/2026-05-20-secret-rotation-during-m5-deploy.md)). All aria-plugin consumers now auto-get LLM secret leak protection by default; no per-project install needed.

**Hook source** (cherry-picked from SilkNode PR #429 v1.2 commit `8eef709`):

- `aria/hooks/secret-guard.sh` (563 lines, executable) — PreToolUse: regex-blocks ~100 risky read patterns (cloud secret managers, K8s/Vault/Nomad secret APIs, .env / id_rsa / .pem / .aws/credentials / .kube/config / etc.). `# guard:ack: <reason>` inline bypass with `~/.claude/logs/guard-bypass.log` audit trail.
- `aria/hooks/secret-scan.sh` (378 lines, executable) — PostToolUse: scans tool output, REDACTs known secret-shaped content before reaching LLM context. Warn-only (exit 0 always, fail-open by design).

**Hook registration** (`aria/hooks/hooks.json`, +2 PreToolUse entries + 1 PostToolUse entry = 3 new entries; pre-existing handoff-location-guard PreToolUse retained):

- PreToolUse `Bash` → secret-guard.sh
- PreToolUse `Read|Edit|Write|MultiEdit` → secret-guard.sh
- PostToolUse `Bash|Read|Edit|Write|MultiEdit` → secret-scan.sh
- **NotebookEdit not registered** (per Tool Matcher decision in proposal §Tool Matcher & Contract).

**Test coverage** (`aria/hooks/tests/`):

- `secret-guard.test.sh` — 208 regression cases (207 from SilkNode upstream + 1 new `${CLAUDE_PLUGIN_ROOT}` substitution runtime test).
- `secret-scan.test.sh` — 44 regression cases.
- **Total: 252/252 PASS** (ship gate satisfied).

**New skill** `aria-doctor` v1.0.0 (`aria/skills/aria-doctor/`):

`check_secret_guard_install()` function detects dual-install state with **5 primary states** + **2 sub-flags**:

- States: `not_installed` / `single_plugin` / `single_local` / `dual_install` / `corrupted_settings`
- Sub-flags (on `dual_install`): `stale_local_version` / `divergent_content`
- 8 unit tests PASS, banner regex spec documented (graceful fallback when no banner)
- R2 audit deferred items closed: BA N1 (not_installed assert-never contract), BA N2 (single_local dual-cause advisory), QA NF2 (banner-missing edge case)

**Convention update** — `standards/conventions/secret-hygiene.md` v1.0.0 → v1.1.0 (additive):

- New §0 Path↔Layer mapping table (Path 1↔Layer 0 / Path 2↔inline / Path 3↔Layer 2)
- New §5 Layer 2 enforcement (plugin SOT paths, exit semantics, Path 2 inline ack, Q1 evidence boundary, Path 1+Layer 2 互补 with known-limitation list)
- New §6 Local copy + plugin coexist mode (5-state aria-doctor pointer + cleanup strategy + backwards-compat guarantee)

**Rule #6 framing** (per memory `feedback_deterministic_structural_skill_rule6_substitute`):

aria-doctor is a deterministic structural skill (pure function: filesystem → JSON state). Rule #6 benchmark uses **structural substitute** (NOT `/skill-creator` LLM AB):

- `aria-plugin-benchmarks/ab-results/2026-05-23-aria-secret-guard-plugin-default-structural/README.md` — substitute framework + 8 test × 5-state coverage matrix
- `aria-plugin-benchmarks/.../atomicity-guard.md` — schema evolution contract (append-only sub-flags, no rename primary state)
- `aria-plugin-benchmarks/.../dogfood-evidence.md` — Aria self in-vivo capture (validates dual_install detection)

**Audit history**:

- post_spec R1: 5 PASS_WITH_WARNINGS, 1 Critical (version conflict) + 12 Major + 17 Minor across 5 agents (tech-lead + backend-architect + qa-engineer + code-reviewer + knowledge-manager)
- post_spec R2: 5 PASS_WITH_WARNINGS, 5/5 R1 ADDRESSED, 0 new Major, 12 new Minor — pragmatic 2-round convergence per memory `feedback_post_spec_audit_pragmatic_convergence`.

**Known limitations** (deliberately NOT fixed in v1.24.0 — would require regex changes with new false-positive risk; ack path is sufficient daily workaround):

- **(a) False-positive**: `cat <script> && grep .env <script>` triggers the `.env` file-read regex even though the source `<script>` is a benign code file (the substring `.env` in the script content matches without context). Parent DEC §4.3. Workaround: `# guard:ack: <reason>` per-command bypass.
- **(b) False-negative**: log-file grep patterns are not in the `risky_patterns` whitelist, so `grep -r 'PASSWORD' /var/log/` slips through. Parent DEC §2.6. Workaround: rely on operator discipline + secret-scan PostToolUse REDACT as second-line defense.
- **(c) False-negative (NEW from TASK-007 dogfood 2026-05-23)**: Bash matcher does NOT catch local `cat | head | tail | less | more <key-file>` for SSH/PEM/PKCS-12 keys (id_rsa / id_ed25519 / *.pem / *.key / *.p12). Only the SSH-wrapper variant (`ssh ... cat id_rsa`) is in the Bash regex; Read/Edit/Write/MultiEdit matcher DOES catch the same file paths via its independent path scan (line 153 of secret-guard.sh). Workarounds: (1) use Read tool instead of Bash `cat` for inspecting key files; (2) secret-scan PostToolUse provides second-line REDACT defense; (3) `# guard:ack:` bypass for legitimate one-off ack'd reads. Owner triage 2026-05-23 (smoke-evidence.md §3.1 F2): Accept as new known-limit; v1.25.x roadmap will extend Bash regex `risky_patterns`.

**Performance budget** (Revised 2026-05-23 post-TASK-007 dogfood):
- p95 < 400 ms per Bash tool event (empirical Aria-self warm = 337 ms)
- p95 < 150 ms per Read|Edit|Write|MultiEdit tool event (empirical = ~102 ms)
- Cold-start (first invocation per session): may reach 600-1400 ms (filesystem + library load)
- Original 100 ms estimate omitted the ~100-pattern regex sweep + multi-stage jq pipeline cost; revised budget reflects measured warm-path behavior
- v1.25.x roadmap: hook perf optimization (compile regex / pre-flatten jq pipeline / single-pass POSIX shell) to reclaim sub-100 ms target
- Owner triage 2026-05-23 (smoke-evidence.md §3.1 F1): Accept with budget revision

**Ship gate** (smoke-evidence.md §3 verdict): **REVIEW → PASS_TRIAGED**
- 0 unexpected_false_positive ✓
- 0 unexpected_false_negative ✓ (after F2 reclassified as known-limit per owner triage)
- 10 daily PreToolUse Bash + Read + Edit events captured with p50/p95 timing
- 3 block-validation events all blocked correctly (B1 nomad-var-get / B2 Read .env / B3 cat id_rsa → reclassified F2)
- 3 PostToolUse scan events (1 REDACT applied + 2 pass-through)
- TASK-008 SilkNode cross-project smoke: P2.5 deferred 7-day post-ship (no SilkNode owner in current session)

**Cross-references**:

- Spec: `openspec/changes/aria-secret-guard-plugin-default/` (archived after merge)
- Parent decision: `.aria/decisions/2026-05-20-secret-rotation-during-m5-deploy.md` §5 (Layer 3 决议)
- Brainstorm decision: `.aria/decisions/2026-05-22-aria-secret-guard-plugin-default-brainstorm.md`
- New memory: `feedback_claude_code_hook_merge_all_fire` (Q1 5-trial empirical evidence)

## [1.23.1] - 2026-05-22

### Fixed — state-scanner `_status` lifecycle-head extraction range (aria-plugin #50)

Spec `state-scanner-status-extraction-range` (Forgejo aria-plugin #50). `_extract_status` 抓取 `> **Status**: ...` 单行时**对单行长度无上限**。大型 spec 把 Status 字段当 mini-changelog 写成 1500+ chars 一长行时,`_normalize_status` 的 `done`/`complete` fallback 会 word-boundary 命中埋在子任务叙述里的 token,把仍 archival-blocked 的 spec 错归 `done` → 错放进 `openspec.pending_archive[]`,污染归档推荐。与已修的 #101 (substring-shadow) 同源不同面 —— #101 修了匹配方式,#50 修提取范围。

- **`_status_lifecycle_head(raw)`** — 新 helper,把 raw Status 截到第一个文档化分隔符 (em-dash `—` / en-dash `–` / 空格包围 ASCII hyphen ` - ` / 半全角分号 `;` `；` / 全角句号 `。`) 前的 lifecycle 头段;逗号 `,` 与 ASCII 句号 `.` 刻意排除 (保护 `Approved, revised` / `v2.0`)。`_normalize_status` 改在头段上分类,签名 `(raw) -> str` 不变。
- **`_status_field_overlong(raw)`** — 新瘦谓词;头段无分隔符且超 200 字符时,`openspec.py` + `requirements.py` collector 发 `status_field_truncated` soft_error (经 scan.py 聚合进 snapshot `errors[]`,exit 10 路径)。
- **token 字典扩展** — `delivered` / `shipped` 加入 `implemented` 分支 (post-merge 已交付语义)。
- `_extract_status` 本身不变 —— `raw_status` 字段仍保留完整 Status 叙述供人类展示 (`raw_status` full / `status` from-head 职责分离)。
- 23 个 regression test (`TestStatusExtractionRangeIssue50Fix` 20 + 2 e2e + 1 requirements e2e);#101 (13) + #73 (8) 既有 regression 全过,0 regression。
- post_spec audit 5-agent convergence R1 (1 Critical + ~10 Important) → R2 → R3 CONVERGED。

## [1.23.0] - 2026-05-20

### Added — state-scanner Phase 1.6.1 inline carry-forward surfacing

Spec `state-scanner-inline-carry-forward-surfacing`(Forgejo Aria #90 primary + #89 superset variant B):state-scanner Phase 1.6 OpenSpec collector 之前**仅**输出 active changes 的 status / id / path 而**完全不识别** `openspec/changes/*/tasks.md` 内累积的 inline `[carry-forward|TODO|defer(red)?|known[ -]gap|PASS-with-note]` 注释。Multi-session AI 接手时对该 backlog blind。

#### Collector enhancement

- **`scripts/collectors/openspec.py`** 新 helper `_extract_carry_forward_annotations(tasks_md_content) -> list[str]`:
  - Pattern: `r'\[(?:carry-forward|TODO|defer(?:red)?|known[ -]gap|PASS-with-note)\b[\s\S]*?\]'`
  - Positional anchoring(token 紧贴 `[`)+ token-end `\b`(防 substring extension `[carry-forwarded-stuff]`)+ `[\s\S]*?` 非贪婪跨行
  - Multi-line normalization:`\r\n` + `\n` + `\r` → single space(CRLF + LF + 单 CR 全 multi-platform)
  - INCLUDE annotations 在 ```` ``` ```` code blocks 和 `<!-- ... -->` HTML 注释内
- `collect_openspec` 集成:per-active-change scan tasks.md(missing OK,silently skip),累积到顶层新字段 `openspec.carry_forward_inventory = {total, active_change_count, by_change}`,empty 时 `total=0` field always present
- Scope:**仅** `openspec/changes/*/tasks.md`(active only,archive 严格不扫,`proposal.md` 不扫)

#### 2-tier recommendation rules

- **`RECOMMENDATION_RULES.md`** 新 §1.89 + §1.895(2-tier 避免 silent floor):
  - `carry_forward_info`(INFO,priority 1.89,1≤total<5,non-blocking)
  - `carry_forward_pile`(WARNING,priority 1.895,total≥5,non-blocking)

#### Tests + dogfood

- **16 unit tests** `tests/test_openspec.py::TestCarryForwardInventory`:9 core + 7 R1-audit gap fills(empty tasks.md / missing tasks.md / proposal.md negative scope / CRLF / nested brackets / archive substring / code-block + HTML comment INCLUDE)
- Full regression: **584/584 tests PASS**
- **Live dogfood**(B.6): baseline 4 → inject 5 → 9 exact match → cleanup → 4 baseline restored,atomicity verified(git diff 0 lines)
- **Rule #6 structural deterministic benchmark**: `aria-plugin-benchmarks/structural/state-scanner-carry-forward/README.md` — AUTO_GATE=true via binary verification per `feedback_rule6_framing_differs_by_skill_type`

#### Schema + docs

- `references/state-snapshot-schema.md` adds `openspec.carry_forward_inventory` schema(additive,schema_version 仍 1.0)
- `SKILL.md` Phase 1.6 表格标注 `carry_forward_inventory` v1.23.0+

#### Audit history

- R1(post_spec): all REVISE,0 critical / ~5 majors / ~12 minors;multi-agent 共识 3/3 Q1 dispatcher + 2/3 regex word-boundary + threshold tier
- R2: all PASS_WITH_WARNINGS,all R1 majors ADDRESSED + 0 new critical/major
- Convergence per `feedback_post_spec_audit_pragmatic_convergence`:unanimous PASS-tier + verdict 改善 + 无振荡 + 0 critical/major

#### Forgejo issues

- Closes #90(primary) + #89(superset variant B per close-by-reference selection table in proposal §Success Criteria)

## [1.22.1] - 2026-05-20

### Fixed — Zero-day dogfood bugs in v1.22.0 handoff collector

3 production bugs surfaced at first dogfood use(同日 v1.22.0 ship 后立即手动跑
`collect_handoff_multibranch` 验证 Layer H 多 track 看板时发现,符合 P2 closeout
Round 8 tech-lead Finding #4 + 新 datetime bug,两 terminals 的 frontmatter 都被误标 legacy):

- **`scripts/collectors/handoff.py::parse_handoff_frontmatter`**:
  YAML 自动把 ISO 8601 timestamp(`updated-at: 2026-05-20T04:50:34Z`)解析为
  `datetime.datetime` 对象,parser `isinstance(val, str)` 类型守卫返回 None →
  全部 v1.22.0+ handoff 被误标 legacy。**Fix**: coerce `datetime.datetime` 或
  `datetime.date` 为规范化 ISO 8601 string (UTC + 'Z' suffix) 后再做 type guard。

- **`scripts/collectors/handoff_multibranch.py::_list_origin_branches`**:
  `git for-each-ref` sort 用 `--sort=-committerdate`(本 hotfix 加),但函数末尾
  `return sorted(branches), None` **再 sort 一次撤销 git 排序** → 20-branch cap 仍
  按字典序选 archive/* + bugfix/* 而非 master/feature/*。Round 8 tech-lead Finding #4
  实质未 fix(那次 fix 只改了 git 命令但漏掉 Python re-sort)。**Fix**: 移除
  `sorted()` 保留 git committerdate desc 顺序;cap 现在按 committerdate 倒序取 top 20。

- **(配套)** Stale "lexicographic order" 错误消息文本更新为 "most-recent by committerdate"。

### Verified

- 双终端实测:`multi-terminal-coordination` (simonfish/dev-claude2, D.3, done) +
  `aria-2-0-m5-replay-reconciler-drift-review-loop-audit` (simonfish/dev-claude, D.3, active)
  都正确出现在 NON-LEGACY tracks 列表
- 108 tests still PASS(无回归)
- 直接 hotfix branch(small isolated patch,不另开 spec)

### Meta dogfood note

3 个 bugs 在 v1.22.0 ship 后 5 分钟内、同日 dogfood 暴露 + 即时修复 ship — spec ship
过程中 5 次真实 race events + 3 次 production bugs 立即可见,**solution validates
itself by being needed AND fixing itself during its own day-zero use**。Memory entry
`feedback_meta_dogfood_solution_validates_self_mid_ship` 沉淀此 pattern。

---

## [1.22.0] - 2026-05-20

### Added — Multi-terminal coordination (Layer H + Layer L + Design A)

Per OpenSpec change `multi-terminal-coordination` (Approved 2026-05-19, per DEC-20260519-001).
Methodology extension addressing multi-terminal concurrent development including **cross-container** (no shared filesystem) scenarios. Real-world race events observed during this ship cycle motivated all three layers (接错棒 / 重复劳动 / 工作树污染).

**Implementation** (3 layers, advisory + 最终一致, pure git remote 不绑 Forgejo):

- **Layer H — Handoff frontmatter schema (Rule #9 §2.3 extension)**:
  - 5 字段机读 frontmatter (`track-id` / `owner-container` / `phase` / `status` / `updated-at`)
  - state-scanner Phase 1 跨分支 fetch + 重建多 track 看板 → 根除单写者 `latest.md` siloing
  - `standards/conventions/session-handoff.md` v1.0.0 → v1.1.0 (additive)
  - `aria/templates/session-handoff.md` frontmatter head + 字段填充指引
  - Backward-compatible: existing handoffs without frontmatter → graceful legacy fallback per mtime + filename

- **Layer L — Orphan ref + claim + reconcile + 急切认领**:
  - `refs/aria/coordination` orphan ref (history-isolated)
  - claim YAML schema v1 (10 fields incl `schema_version` + `superseded_from`)
  - file-per-writer partitioning (`claims/<container-id>/<session-id>.yaml`) → push 永不写他人文件
  - reconcile 4-rule deterministic protocol (early `claimed_at` / done takeover / `stale_ttl` takeover / lex tiebreak / `clock_skew` CONFLICT downgrade)
  - `scripts/phase1_gate.py` 9-step 急切认领 (fetch → reconcile → push claim → release to Phase B)
  - 7-case `failure_handlers.py` (non-ff retry / `auth_failed` no-retry / `disk_full` / partial fetch / orphan bootstrap / `user_decision` callback)
  - claim lifecycle (acquire / heartbeat 10min / release / `stale_ttl` 30min / GC archive)

- **Design A — Conditional worktree** (per-container concurrent ≥2 tracks):
  - `lib/concurrent_tracks.py`: `count_concurrent_tracks` 检测 `needs_worktree`
  - `lib/worktree_manager.py`: create / list / remove / cleanup_on_release / auto_cleanup_done_tracks
  - Submodule independent checkout via `git worktree add` semantics
  - 误用保护: dirty worktree default refuses cleanup; archive mode preserves history

**New files** (10 lib modules + 2 scripts + 1 doc + 3 tests):
- `aria/skills/state-scanner/lib/` — claim_schema / identity / track_id / coordination_ref / constants / claim_lifecycle / gc / reconcile / failure_handlers / concurrent_tracks / worktree_manager
- `aria/skills/state-scanner/scripts/phase1_gate.py`
- `aria/skills/state-scanner/scripts/renderers/track_board.py` (P1 + collision/clock-skew upgrade)
- `aria/skills/state-scanner/scripts/writers/latest_md_writer.py`
- `aria/skills/state-scanner/docs/rule9-5layer-matrix.md`
- `aria/skills/state-scanner/tests/test_p1_layer_h.py` + `test_reconcile_golden_table.py` + `test_race_window.py` + `test_failure_injection.py` (108 tests total)

**5-layer enforcement matrix** (Rule #9 全覆盖):
- L1 hook `handoff-location-guard.sh` 文档化 "无需改动 — 仅检查路径不检查内容"
- L2 collector `handoff.py` 加 `parse_handoff_frontmatter` helper + frontmatter-aware
- L3 state-scanner: Phase 1.16 `coordination_fetch` + Phase 1.17 `handoff_multibranch` + multi-track board
- L4 规约 SOT: `standards/conventions/session-handoff.md` §2.3
- L5 D.3 template: `aria/templates/session-handoff.md` frontmatter head

**CLAUDE.md Rule #9 Extension** (Aria 主仓): 引用本 v1.22.0 Spec + DEC-20260519-001

**Audit trajectory**:
- post_spec R1 (5 agents convergence): PASS_WITH_WARNINGS 5/5, 13 major dedupe
- post_spec R2 (v2 fixes verify): 4 PASS + 1 PASS_WITH_WARNINGS (全 minor) → 实质 unanimous PASS, 0 critical / 0 major
- post_implementation R8 (P2 final, informal): tech-lead **READY_TO_MERGE** + code-reviewer **SHIP_NOW** (15 minor, all `blocks_merge: no`)

**Rule #6 structural benchmark**: `aria-plugin-benchmarks/ab-suite/multi-terminal-coordination/benchmark.yaml` + result `ab-results/2026-05-20T042320Z-multi-terminal-coordination/` with AUTO_GATE=true (4 metrics, 所有 delta > 0,所有 threshold 满足);human_review pending per Rule #6 framing.

**Dogfood**: `.aria/dogfood-reports/multi-terminal-coordination-2026-05-20.md` 含本 session 真实 race 实证 (3 organic events: wrong-baton / push-reject / submodule-detach) + counterfactual analysis;真实 metric 数值待 master merge 后 `.aria/scripts/dogfood/measure_multi_terminal.py` 运行收集 (pending verdict)。

**Refs**:
- Spec: `openspec/changes/multi-terminal-coordination/` (Approved)
- Decision: `docs/decisions/DEC-20260519-001-multi-terminal-coordination.md`
- Closeout notes: `.aria/notes/multi-terminal-coordination-{p1,p2}-closeout.md`

---

## [1.21.4] - 2026-05-20

### Fixed — state-scanner sister-bug bundle: locale crash + transitional status

- **`skills/state-scanner/scripts/collectors/_common.py:_run`** (Aria #61):
  Windows CJK locale crash. `subprocess.run(..., text=True)` was falling back
  to `locale.getpreferredencoding()` (GBK on Chinese Windows) and crashing on
  UTF-8 git output (CJK commit messages / emoji per aria-standards
  git-commit.md 双语规范). 100% of `scan.py` runs failed on Chinese Windows
  with `UnicodeDecodeError: 'gbk' codec can't decode byte 0xaf` → exit 30.
  Fix: explicit `encoding="utf-8", errors="replace"` + defensive
  `UnicodeDecodeError` catch returning rc=125 (mirrors `TimeoutExpired` /
  `FileNotFoundError` softening — `_run` contract preserved: never raises).

- **`skills/state-scanner/scripts/collectors/_status.py:_normalize_status`**
  (Aria #73): transitional status `Implementation-Complete-Pending-Obs`
  mis-classified. Original v3.0 bug ("→ done", false-positive
  `pending_archive`) was incidentally migrated to "→ pending" by v1.20.0
  #101 fix, which wrongly surfaced the spec as a "待启动" item via
  `requirements.py:56` priority_items filter
  (`status ∈ {in_progress, ready, pending}`). Aether 2026-05-04 real-world
  hit: `migrate-docker-data-root-to-local-ssd` Spec with 24h obs window.
  Fix: new transitional family ahead of pending — hyphenated phrases
  `implementation-complete` / `implementation-done` route to `implemented`
  (the canonical lifecycle slot for "post-merge, awaiting verify/archive"
  per SKILL.md token dictionary). No new state introduced.

### Tests

- **`tests/test_common.py`** (NEW, 6 tests in `TestRunUtf8Encoding`):
  CJK roundtrip / emoji roundtrip / mixed ascii+CJK+emoji / non-zero rc /
  invalid-bytes errors=replace / command-not-found rc=127. Covers `_run`
  contract end-to-end.
- **`tests/test_openspec.py::TestStatusNormalizationIssue73Fix`** (NEW, 8 tests):
  primary case / alternate spelling / narrative form / no-pending-collision /
  no-done-collision / archived-precedence / unimplemented-shadow-guard /
  phrase-anywhere.
- **Suite**: 460/460 PASS (+14 new). Smoke importlib benchmark: 15/15 PASS.

### Closes

- Forgejo Aria #61
- Forgejo Aria #73

### Spec

- `openspec/changes/state-scanner-bugfix-locale-and-transitional-status/`
  → archived to `openspec/archive/2026-05-20-...` at release ship

---

## [1.21.3] - 2026-05-17

### Fixed — issue-triage D3 schema conformance (H3 iteration-2 + iteration-3)

- **`skills/issue-triage/SKILL.md` v1.0.0 → v1.2.0**:
  - **iteration-2** (anti-hand-author): Step 0 🚫 prominent block + Stage 1
    mechanical gate. *Benchmark-disproven as the D3 cause* — kept as
    defense-in-depth (0 regression, valid for weaker models / future drift).
  - **iteration-3** (the real D3 fix): Stage 3 now inlines the exact schema
    enums verbatim — verdict (7), severity (4, no "medium"),
    recommended_action (4, no "schedule") — at the fill point instead of
    deferring to a separate conventions file. Step 6 inlines ReproCase
    required fields (case_id was the #1 omission). New Stage 3.5 best-effort
    `jsonschema` self-check before comment synthesis.

- **Root cause** (corrected): the 2026-05-13 benchmark misdiagnosed D3 0/3
  as hand-authoring. Re-benchmark proved `script_produced 8/8` (zero
  hand-authoring on Opus 4.7); real cause = AI free-texts schema-enum
  fields with plausible-but-invalid values when enums aren't inlined.

- **Benchmark** (`aria-plugin-benchmarks/ab-results/2026-05-17-issue-triage-iter2/`):
  D3 with_skill **0/4 → 4/4** (iter-1 v1.1.0 → iter-2 v1.2.0), baseline
  v1.0.0 stays 1/4 — causal, baseline-controlled delta. Rule #6 PASS
  (capability-type Skill, 不可协商, full LLM AB — deterministic-substitute
  not applicable).

---

## [1.21.2] - 2026-05-17

### Docs/clarity — H1 follow-up (PR #46 + #4 audit Important items)

- **`hooks/handoff-location-guard.sh`**: added NOTE clarifying `set -e` is
  NOT the safety mechanism — the `DECISION=$(...)` command substitution masks
  python exit codes; safe behavior is the explicit fail-open PASS fallthrough
  (PR #46 audit Important-1; comment-only, behavior unchanged)
- **`RECOMMENDATION_RULES.md`**: `handoff_drift` rule clarified — added
  `degradation: true` flag + tri-state `non_blocking` semantics table
  (`non_blocking:true` advisory / `non_blocking:false` strong-signal /
  `+degradation:true` blocking-degradation / `blocking:true` hard-block),
  aligning handoff_drift with established `prd_draft_blocking` precedent
  (PR #46 audit Important-2)
- **`references/state-snapshot-schema.md`**: added explicit note that
  `latest.md` (pointer) is never itself a candidate handoff doc —
  excluded from `latest_path`/`exists`/`misplaced_files`; dir with only
  `latest.md` → `exists=false` (PR #46 audit Important-3)
- **(`standards/conventions/session-handoff.md`)**: `{archive-date}`
  placeholder filled to `2026-05-15` (real H0 archive date) — PR #4 audit
  Minor m5, companion aria-standards PR

No behavior change — documentation/clarity only. 446/446 suite + 10/10
hook smoke pass (pre-existing issue-cache-freshness flake unrelated).
Level 1 quick-fix per `feedback_closeout_found_bug_level1_hotfix`.

---

## [1.21.1] - 2026-05-16

### Fixed — H5 handoff collector mtime/pointer divergence (post-H0 closeout finding)

- **`collectors/handoff.py`**: `latest_path` now prefers `docs/handoff/latest.md`
  pointer target (human-maintained semantic "Latest") over raw mtime-max.
  mtime is fallback only (pointer absent / unparseable / stale target).
  - New `_parse_latest_pointer()` helper (regex on `**Latest**:` line)
  - New additive `latest_source` field: `"pointer"` | `"mtime"` | `null`
  - New `soft_error("handoff_pointer_target_missing")` for stale pointer
  - Schema stays `"1.0"` (additive)
- **Why**: discovered at H0 closeout — an H0 handoff edited post-hoc (rebase/
  closeout finalize) got newest mtime and shadowed the newer US-025 handoff;
  collector reported wrong "latest", defeating H0's anti-miss purpose.
  Memory: `feedback_handoff_mtime_vs_pointer_divergence`.
- **Tests**: +4 (TestLatestPointerPriority: pointer-wins / no-pointer-mtime /
  stale-pointer-soft-error / self-ref-ignored). 446/446 suite pass.
- **Docs synced** (Rule #3): schema doc + SKILL.md handoff-awareness +
  standards/conventions/session-handoff.md §3.2

---

## [1.21.0] - 2026-05-14

### Added — Ten-step cycle Phase D.3 session-handoff stage (Spec: aria-ten-step-session-handoff-stage, Forgejo Aria #92)

- **New Phase 1.15 `handoff` collector** (`skills/state-scanner/scripts/collectors/handoff.py`):
  - Scans `docs/handoff/*.md` by mtime DESC for latest handoff doc
  - Excludes `latest.md` pointer file (real handoff docs only)
  - Detects misplaced `.aria/handoff/*.md` files → `misplaced_files` field
  - Emits soft_error on permission-denied / stat-failure paths
  - Adds top-level `handoff` field to snapshot (schema 1.0 additive — no version bump)
  - 11 unit tests covering mtime sort, age_hours, schema, edge cases, latest.md exclusion, permission errors

- **New phase-d-closer §D.3 session-handoff step** (`skills/phase-d-closer/SKILL.md`, version 1.0.0 → 1.1.0):
  - Trigger: 4-level fallback (workflow-state.json::session.started_at > 4h → cycles shipped ≥ 2 → phase markers ≥ 2 → user prompt with default yes)
  - Output path **hardcoded** `docs/handoff/{YYYY-MM-DD}-{slug}.md` (L5 enforcement)
  - Auto-updates `docs/handoff/latest.md` pointer
  - Cross-platform stat hint (Linux/macOS/portable Python)

- **New 9-section handoff template** (`templates/session-handoff.md`):
  - §0 入口 / §1 已完成 / §2 carry-forward / §3 风险 / §4 实战教训
  - §5 多维度同步 / §6 next session 入口 / §7 提交清单 / §8 Memory entries

- **New PreToolUse hook `handoff-location-guard.sh`** (`hooks/handoff-location-guard.sh`):
  - Blocks Write/Edit/NotebookEdit to `.aria/handoff/*.md`
  - Cross-platform regex (POSIX `/` + Windows `\` separator char class)
  - Resolves symlinks via `Path.resolve()` to defeat circumvention
  - JSON deny payload (preferred) + exit-2 fallback (`ARIA_HOOK_DENY_MODE=exit2`)
  - 10 shell smoke test cases (run_tests.py 集成 via subprocess wrapper)

- **New state-scanner recommendation rule `handoff_drift`** (priority 1.91, between `audit_unconverged` 1.9 and `custom_check_failed` 1.95):
  - Trigger: `snapshot.handoff.misplaced_files != []`
  - Workflow: `migrate-handoff-drift` (4-step bash: git mv + update latest.md + rmdir + commit)
  - Confidence 95%, not auto-execute (file move 涉及 git history,需用户 confirm)

- **New convention SOT `standards/conventions/session-handoff.md`** (`aria-standards`):
  - Mirrors Rule #7 secret-hygiene structure
  - 5-layer enforcement matrix documented
  - Migration notes for downstream projects
  - Source incidents (4 dogfood)

- **CLAUDE.md Rule #9 ship-time 激活**:
  - Position: after Rule #8 pre-merge gate
  - Mirrors Rule #7 structure (要点 / 触发场景 / Source incidents / Exception / 详细规范 ref)
  - 4 dogfood evidence > Rule #7/#8 (no observation period needed)

- **Aria self migration**: 6 `.aria/handoff/*.md` files migrated to `docs/handoff/` via `git mv` (100% similarity preserved). `docs/handoff/latest.md` pointer corrected to truly newest doc.

### Quality

- pre_merge audit R1 SCOPE_OK_R1 — 3 agents convergence (backend / knowledge / qa), 0 Critical, 5 Major inline-fixed (collector double stat / macOS stat / silent permission-denied / latest.md wins mtime / hook test discovery)
- 442 Python unit tests + 10 shell hook smoke tests (100% pass, no regression)
- 4 dogfood incidents (SilkNode 2026-05-09 + Aria self 2026-05-13 ×3 含 H0 spec 起草本 session)

### Forgejo Issues

- Closes #92 (ten-step cycle session-handoff stage proposal)

---

## [1.20.0] - 2026-05-13

### Added — `issue-triage` Skill (Spec: aria-issue-triage-sop, Forgejo Aria #101)

- **New Skill `issue-triage`** (`skills/issue-triage/`):
  - 6-step standard SOP for triaging issues filed against Aria-managed projects
  - `scripts/triage.py` (stdlib-only Python) + 6 sub-collectors (Step 1-5
    mechanical) + JSON schema with `partial-repro` conditional (`if verdict ==
    "partial-repro" then deviation_note required`)
  - 7-verdict dictionary including **`partial-repro`** (new — captures cases
    where issue self-report differs from actual reproduction; born from #101
    where issue claimed 4/4 hit rate but actual was 2/4 primary + 2/4 secondary)
  - Orthogonal fields: `severity` (critical/major/minor/trivial) +
    `recommended_action` (hotfix/next-cycle/backlog/close)
  - Step 6 (reproduction) supports 3 exit modes: `auto` / `pause` / `skip`
  - Cross-repo support: 5-path fail-soft version chain
    (plugin.json → .claude-plugin/plugin.json → VERSION → package.json → pyproject.toml)
  - Rule #7 secret-hygiene compliant: single subprocess chokepoint with
    `capture_output=True`, AST-verified zero leaks
  - 115 unit tests + CI workflow YAML, full schema validation gate

- **Truth-source convention** (`aria-standards`):
  - New SOT doc `standards/conventions/issue-triage.md` (464 lines) — 6-step
    SOP definition, verdict dictionary, exception template
  - SKILL.md references SOT (no duplication) — mirrors Rule #7
    secret-hygiene.md pattern

- **Skill count**: 30 user-facing → **31 user-facing** (6 internal unchanged)

### Fixed — state-scanner `_normalize_status` (Spec: aria-issue-101-status-normalize, Forgejo Aria #101)

- **Bug 1 — substring shadow class**: `done` / `complete` / etc. token checks
  used `if X in low` which matched substrings. Status strings like
  `"Approved (Rev2 CONVERGED) — Phase A done"` matched `done` and returned
  `status=done` before reaching `approved`, causing `pending_archive` false
  positives → silent risk of WIP spec moved to archive on user accept of
  state-scanner recommendation.

- **Bug 2 — missing `implemented` token**: Status values like
  `"Implemented (Phase B PR-A merged) — post-deploy 验证后归档"` returned
  `unknown` (not in token dictionary). Caused state-scanner to drop legitimate
  Implemented specs from active classification.

- **Fix — word-boundary regex** (`\b<token>\b` via new `_has_token` helper):
  - Root-causes the entire substring-shadow class
  - Bonus pre-existing bug fixes: `inactive` no longer matches `active`,
    `incomplete` no longer matches `complete`
  - Prevents would-be regression: `unimplemented` does not match `implemented`

- **Priority chain refined** per R1 audit BA-M2:
  - Terminal (archived/deprecated) → pending family → in_progress family →
    **approved → implemented** (gatekeeping state before post-merge state) →
    reviewed/active/ready → done/complete (LAST fallback)

- **New lifecycle state `implemented`**: Post-merge state, between `approved`
  and `done`. For specs with code merged but awaiting post-deploy verify /
  monitoring / archive trigger.

- **state-scanner SKILL.md** adds "Status 字段最佳实践" section: supported
  token table with priority order + recommended format examples + anti-pattern
  educational notes (historical shadow traps now safe under word-boundary).

- **Tests**: New `TestStatusNormalizationIssue101Fix` class with 13 cases
  (4 #101 真实 strings + 4 shadow guards + 5 positive regression). Full
  state-scanner test suite: 414 → 427, **0 regression**.

- **Live verify**: Aria itself `pending_archive` false positives **4 → 0**
  on current active specs.

### Methodology

- **Two cycles single-day completion** demonstrating triage SOP value:
  1. `aria-issue-triage-sop` (Phase A+B+C+D, 8 task groups, 3 repos) —
     2 audits (R1+R2 post_spec SCOPE_OK_R2), T5 dogfood PASS, T8 Rule #6
     benchmark +21.8pp overall / +53.3pp structural
  2. `aria-issue-101-status-normalize` (Phase A+B+C+D, deterministic bug fix) —
     post_spec R1 SCOPE_OK_R1, Rule #6 deterministic AB +77pp (pre 3/13 vs
     post 13/13), 0 regression
- **Public dogfood evidence**:
  - Manual triage: https://forgejo.10cg.pub/10CG/Aria/issues/101#issuecomment-5972
  - AI dogfood: https://forgejo.10cg.pub/10CG/Aria/issues/101#issuecomment-6019
- **Decision memo**: `docs/decisions/2026-05-13-rule-9-deferral.md` (main
  Aria repo) — Rule #9 (issue triage enforcement) deferred, requires
  ≥3 dogfood + 1 missed-triage incident before reconsidering

### References

- Spec archive: `openspec/archive/2026-05-13-aria-issue-triage-sop/`
- Spec archive: `openspec/archive/2026-05-13-aria-issue-101-status-normalize/`
- Audit reports: `.aria/audit-reports/post_spec-{R1,R2}-2026-05-13-*.md`
- Benchmark archive: `aria-plugin-benchmarks/ab-results/2026-05-13-issue-triage/`
- Benchmark archive: `aria-plugin-benchmarks/ab-results/2026-05-13-state-scanner-issue-101-fix/`
- Closes: Forgejo Aria #101

---

## [1.19.0] - 2026-05-10

### Added — phase-c-integrator pre-merge gate (Spec: phase-c-integrator-pre-merge-gate, Forgejo Issue #60)

- **D1 — phase-c-integrator C.2.4 Pre-Merge Precondition Gate** (`skills/phase-c-integrator/`):
  - SKILL.md version 1.2.0 → 1.3.0; new sub-step C.2.4 inserted between PR
    creation and C.2.5 multi-remote push.
  - Consume aether `--in-flight` primitive (aether-cli #116, SHA `f29abee`
    2026-05-06). aria-side verdict computation (P0-B `aether-pre-merge-check`
    skill never shipped).
  - Three-state verdict: `green` (passing + no in-flight) / `wait` (passing +
    in-flight OR pending) / `fail` (failing OR primitive error).
  - 8 new config keys under `phase_c_integrator.pre_merge_gate.*`: `enabled`,
    `primitive_preference`, `no_aether_fallback`, `wait_timeout_seconds`,
    `wait_check_intervals`, `primitive_call_timeout_seconds`, `poll_chunk_seconds`,
    `user_escape_hatch`.
  - Helper `scripts/pre_merge_gate.py` (~290 lines, stdlib + subprocess only)
    + 20 unit tests (`tests/test_pre_merge_gate.py`).
  - Subprocess hardening: `subprocess.run(timeout=N)` + max 3 retry attempts
    (5s/15s/45s backoff); aether binary version pre-flight check (greps
    `--in-flight` in `aether ci status --help`).
  - Naming clarification: phase-c-integrator-tier C.2.4 (orchestrator) ≠
    branch-manager-internal C.2.4 (`等待审批`); independent label namespaces.
- **D2 — workflow-runner `wait_recoverable` error type + `gate_state` schema**
  (`skills/workflow-runner/`):
  - SKILL.md version 2.2.0 → 2.3.0; new §Pre-Action Gate State + §wait_recoverable
    error type + §Ctrl-C 检测机制 + §Resume 语义 sections.
  - workflow-state-schema.md `format_version: 1.0 → 1.1` (additive only); new
    `gate_state` top-level optional block with field descriptions and migration
    table entry (v1.0 → v1.1: gate_state default null).
  - Defensive access pattern: `state.get("gate_state") or {}` documented.
  - Reference impl `scripts/gate_state_helper.py` (~190 lines, stdlib only)
    + 22 unit tests (`tests/test_gate_state_helper.py`): lifecycle (create /
    increment / clear) + corruption recovery + interrupt flag-file lifecycle
    (clear / set / detect / latest-wins) + polling sleep chunk with mid-sleep
    interrupt detection (injectable `sleep_func` for deterministic tests).
- **config-loader/SKILL.md**: 7 validation rules for new
  `phase_c_integrator.pre_merge_gate.*` block.

### Background

2026-05-02 SilkNode incident: PR-321 merge cancelled PR-322 main CI Run #3161
(459s deployment observability lost). Root cause: Forgejo Actions concurrency
rule + Nomad single-job topology + missing pre-merge in-flight CI check in aria
workflow. Spec passed post_spec audit R1+R2 (4 Critical → 0, unanimous
PASS_WITH_WARNINGS). T1.0 spike revised D1 design after discovering the
upstream `aether-pre-merge-check` skill was never shipped — only the underlying
`aether ci status --in-flight` query primitive exists.

### Tests

42 new unit tests, all pass (20 D1 pre_merge_gate.py + 22 D2 gate_state_helper.py).

### Backward compatibility

- `pre_merge_gate.enabled: false` config preserves v1.18.0 behavior bit-for-bit
  (gate skipped entirely).
- `.aria/config.json` without `pre_merge_gate` block → config-loader fills
  defaults (`enabled: true`); workflow infrastructure invokes gate.
- Projects without aether plugin: `no_aether_fallback: skip_with_warning`
  default emits a workflow-report warning but does not block.
- workflow-state.json v1.0 files migrate transparently to v1.1 on read with
  `gate_state: null` default.

## [1.18.0] - 2026-05-09

### Added — state-scanner inter-cycle surfacing (Spec: state-scanner-inter-cycle-surfacing)

- **G2 — UPM `## Pending Followups` markdown table parser** (`collectors/upm.py`):
  column normalization (English + Chinese aliases), pipe-escape handling,
  priority normalization (P0..P3 case-insensitive or `unknown`), BA-10 fullwidth
  U+3000 rejection in heading regex.
- **G3 — handoff_doc pointer detection** (`collectors/upm.py`): primary regex
  with explicit Chinese/English/Emoji enumeration + R2-converged fallback (BA-02
  form, no standalone `入口`); three-state path resolution (URL / absolute /
  relative) with fail-soft `unsupported_path_format` + `handoff_path_escapes_project`
  soft_errors.
- **G4 — in-progress US `priority_items[]` derived view** (`collectors/requirements.py`):
  filtered + sorted view of `items[]` (no fs re-glob); 3-level stable sort
  (status_order ASC → mtime DESC → path LEX ASC); configurable limit via
  `state_scanner.priority_items_limit` (default 5).
- **TX.0 — `git.status_clean` derived bool** (`collectors/git.py`): `staged_files == []
  AND unstaged_files == []`; untracked excluded by design; fail-soft `False`.
- **RECOMMENDATION_RULES.md v2.11.0**: 2 new rules — `pending_followups_p1`
  (priority 1.85) + `resume_in_progress_us` (priority 1.88).
- **state-snapshot-schema.md**: 4 nested-field sections + backward-compat contract
  + `errors[]` enum (`unsupported_path_format` + `handoff_path_escapes_project`).
  Schema version stays `"1.0"` (additive only).
- **`normalize_snapshot.py` DROP_KEYS**: `raw_row` + `raw_match` to stabilize
  canonical form against upstream markdown drift.

### Changed
- **state-scanner SKILL.md T5 兜底降级**: 阶段 2 "完整性兜底" 段从 17 行 (4 触发
  条件 + 3 AI 主动 Read/Grep + 过渡说明) 缩减为 ~9 行 sanity check (collector
  字段缺失检测 → soft warn). T5 inline AI guidance 由机械化 collector 字段替代.

### Fixed (sub-PR (b) R2 audit corrections)
- **upm.py error-path schema contract**: 3 error paths (no-UPM-file / read-error /
  block-not-found) now correctly OMIT `handoff_doc` key per schema §upm L160 contract
  (was emitting `handoff_doc: null`, conflating "scanner ran no match" with "no UPM
  to scan"). Pre_merge backend-architect Major closed.
- **schema.md "planned for TX-G2/G3/G4" labels**: replaced with "shipped sub-PR (b)
  2026-05-09" + Implementation history blockquotes. CLAUDE.md rule #3 violation
  closed (knowledge-manager R1+R2 Major).

### Tests
**+39 net-new tests** (372 baseline → 414 on aria submodule master):
- sub-PR (a) aria-plugin#37: +5 (status_clean derived + fail-soft + 4 normalize rules)
- sub-PR (b) aria-plugin#38: +32 (24 initial G2/G3/G4 + 8 R2 corrections)
- sub-PR (c) (this PR): +4 backward-compat verify (TX.6)

### Pre-merge audits (multi-agent convergence loop, 4 agents per round)
- sub-PR (a) aria-plugin#37: 4 rounds, R3==R4 converged, 4/4 PASS, 0 Critical/Major
- sub-PR (b) aria-plugin#38: 5 rounds, R4==R5 converged after 8 R2 corrections
- sub-PR (c) (this PR): see PR description

### Refs
- Spec: `openspec/changes/state-scanner-inter-cycle-surfacing/proposal.md`
- Sub-PR sequence: aria-plugin#37 (a, prereq) → aria-plugin#38 (b, collectors) →
  this PR (c, cleanup + version bump)
- Issue: 10CG/Aria#85 (SilkNode inter-cycle surfacing gap forcing function)

### Marketplace.json sync
- 修复 `marketplace.json` 自 v1.17.6 起的版本漂移 (相对 plugin.json 落后 1 minor).
  本次同步至 v1.18.0 闭环.

## [1.17.7] - 2026-04-28

### Fixed

- **state-scanner issue_scan _normalize_items silent bug** — 现代 Forgejo (≥1.21) 给 `/issues` endpoint 的每个 issue payload 都附加 `"pull_request": null` 字段 (与 PR 共用 schema). 旧实现用 `if "pull_request" in raw: continue` 仅检查 key 存在性, 把**所有真实 issue** 误判为 PR 静默过滤掉 → `open_count=0`, 无 `fetch_error`, `source="live"` (genuinely successful fetch but completely wrong filter result).

#### Repro & evidence

- 实测案例: Aether 项目 (10CG/Aether) 有 24 个 open issues, 但 state-scanner 报告 `issue_status.open_count=0`. recommendation engine 在 issue 通道完全失明, 无法推荐任何 issue-driven 工作.
- forgejo CLI 直接 `GET /issues?type=issues` 返回 20 issues 但 `_normalize_items` 输出 0.

#### Fix

- **File**: `aria/skills/state-scanner/scripts/collectors/issue_scan.py:336`
- 改用值类型检查: `if isinstance(raw.get("pull_request"), dict): continue`
- PRs 携带嵌套 dict (含 `merged`, `state` 等); issues 携带 `None` 或 key 缺失. 检查值类型而非 key 存在与否.
- URL `/pulls/` 第二条 belt-and-suspenders guard 保留 (兼容旧 Forgejo / corner case).

#### Test

- 旧 `test_qa_c2_pull_request_filter` 用 `pull_request: {}` (空 dict) 模拟 PR, 没覆盖现代 Forgejo 的 `null` 情形 → 测试通过 production 漏 → 漏修.
- 新增回归测试 `test_modern_forgejo_pull_request_null_on_issues`: 3 个 mixed item (2 个 `pull_request: None` issue + 1 个 `pull_request: {merged: False}` PR), 期望保留 2 个 issue.
- 86 tests 全绿 (新增 1 + 已有 85 不变).

### Bug 来源

- **upstream Forgejo 1.21+ 的 schema unification**: 新版本统一 issue/PR payload schema, 给 issue 也附 `pull_request: null` 标识 "非 PR". 旧 `_normalize_items` 写于该变更之前, presence-only check 的隐式假设 (PRs 才有 pull_request key) 失效.
- **测试盲区**: 既有测试用 `pull_request: {}` 假 PR, 与现代 Forgejo 的 null issue 形态完全不同, 无法触发 bug.
- 影响: 任何接 aria-plugin 1.17.6 及以下版本到 Forgejo ≥1.21 的项目, recommendation engine 都看不到 issue.

### 跨项目影响

下游 (e.g. Aether) 升级到 1.17.7 后建议:
- 删 `.aria/cache/issues.json` 让 scan 重新 fetch
- 确认 `state-scanner` `issue_status.open_count` 与 `forgejo GET /repos/<owner>/<repo>/issues?state=open` 实测一致
- 可能需要把 `.aria/config.json` `state_scanner.issue_scan.limit` 调高 (默认 20, Aether 24 个 open 时已超出)

## [1.17.6] - 2026-04-26

### Added

- **verify_post_push.py SHA prefix-match (Spec `verify-post-push-sha-prefix-match`)** — Round-2 audit P2.2 spike-verified real bug

#### Script changes

- **File**: `aria/skills/git-remote-helper/scripts/verify_post_push.py`
- 新增 `_sha_match(actual, expected) -> bool` 辅助函数 + `_MIN_SHA_PREFIX = 7` 常量
- 第 147 行 `if sha == expected_sha:` 改为 `if _sha_match(sha, expected_sha):`
- 语义: `actual.startswith(expected.lower()) AND len(expected) >= 7`
- 短于 7 字符 → reject as False (避免 collision 假阳性)
- full 40-char happy path 字节级一致 (40-char.startswith(40-char) ⇔ ==)

#### Doc changes

- `aria/skills/git-remote-helper/SKILL.md:101`: 示例 `--expected-sha=19f2861` → full 40-char
- `aria/skills/git-remote-helper/references/api.md`: 4 处示例 `19f2861a3b4c5d6e7f8a9b0c` (24-char) → full 40-char; `--expected-sha` 字段说明追加 prefix 兼容性

#### Bug 来源

- doc 自爆: SKILL.md/api.md 示例本身用短 SHA, 用户照抄触发 script 严格 `==` mismatch
- production safety: Aria phase-c-integrator C.2.5 调用流程用 `git rev-parse HEAD` (full 40-char), happy path 不触发, 但新用户 onboarding 是 trap

### P2.1 closed as FALSE POSITIVE

- Round-2 catalog P2.1 (verify_post_push.py 早退 vs all_match) 经 spike 证伪
- script line 147 早退在 per-remote retry loop (line 138) 内, 不跨 outer `target_remotes` loop (line 186); line 198 `all_match=all(...)` 正确聚合
- catalog 自标 verifiability=LOW, spike 闭环

### Changed

- 单 Spec patch (sister-bug bundle 因 P2.1 证伪缩水到单 Spec, 适用 `feedback_level2_patch_no_benchmark.md`)
- 100% 向后兼容 (full SHA happy path 字节级不变; 仅放宽 short prefix 接受度)

### Migration

- 现有 caller 用 full 40-char SHA → 行为不变
- 新 caller 可用 ≥7-char prefix (与 `git show`/`git checkout` 习惯一致)
- 现有 caller 用 <7-char SHA → **会变为 reject**, 需升级到 ≥7-char (实际上 Aria 流程没人这么传)

## [1.17.5] - 2026-04-26

### Added

- **Round-2 audit P1.3 + P2.3 sister-bug bundling** — 双 Level 2 micro-Spec 打包发版, audit-engine 子系统第二批 sister-bug (前批 v1.17.4 P0.2 文件名 uniqueness)

#### P1.3: audit-engine finding ID determinism

- **File**: `aria/skills/audit-engine/SKILL.md` 第 220-233 行 + `references/convergence-algorithm.md` 第 28-42 行
- **改动**: finding `id` 字段从 prose 占位符 `"auto-generated-hash"` 显式规范化为 `sha256(category:scope:severity:type)[:8]` 8-char hex prefix; 与 4-tuple `comparison_key` 同步 (4-tuple 相等 ⇔ ID 相等)
- **跨轮稳定性**: 同 finding 在 R1/R2/RN 由不同 agent 报告 → 同 ID; severity 升级 → ID 改变 (符合 comparison_key 不收敛逻辑)
- **触发**: 2026-04-26 Round-2 latent-bug audit P1.3 (catalog `openspec/archive/2026-04-25-round-2-latent-bug-audit-findings/proposal.md`)
- **价值**: audit-driven fix inline 注释 `R1-a3f2c9b1 fix:` 跨轮稳定可追溯; 4 agent 同时报相同 finding 不重复计数

#### P2.3: audit-engine 0-finding stability gate

- **File**: `aria/skills/audit-engine/references/convergence-algorithm.md` 第 44-52 行边界条件表
- **Spike Result**: 真 bug 验证 ✓ — 文档 line 48 "空结论集 (两轮都无结论) | 视为收敛" 与 memory `feedback_audit_convergence_pattern.md` + `project_premerge_iteration_pattern.md` 实战教训冲突
- **改动**: 边界条件表加 stability gate 行: 首轮 0-finding 不视为收敛, 必须进入 Round 2 作 stability confirmation. 等价表达式 `converged = (current_set == previous_set) AND (current_set != ∅ OR round_number >= 2)`
- **经验来源**: aria-plugin v1.16.0 trajectory 24→2→1→0→0 (R5=∅ 后仍跑 R6=∅ 才声称收敛)
- **触发**: Round-2 audit P2.3 spike-first 调查 (符合 `feedback_spike_first_for_data_hypotheses.md`)
- **价值**: 消除 agent context 异常导致首轮 0-finding 假阴性收敛风险

### Changed

- 双 doc-only 改动 (无 scripts 修改), 100% 向后兼容
- audit-engine 子系统连续两批 sister-bug bundling (v1.17.4 文件名 + v1.17.5 ID/stability), 验证 sister-bug 模式在同子系统多 micro-bug 场景的可重复性

### Migration

- 现有 audit 报告: 旧 finding `id` 字段保留, 不强制重新计算 (向后兼容); 新报告按 sha256 规范生成
- 现有 0-finding 收敛历史: 已成功收敛的 audit 不回溯; 新 audit 按 stability gate 规则执行

## [1.17.4] - 2026-04-25

### Added

- **Round-2 audit P0 sister-bug bundling** — 双 Level 2 micro-Spec 打包发版 (`requirements-validator-status-i18n-alignment` + `audit-engine-report-filename-uniqueness`)

#### P0.1: requirements-validator Status i18n alignment

- **File**: `aria/skills/requirements-validator/SKILL.md`
- **改动**: 第 100-148 行 PRD/Architecture/User Story 的 `version_header.required_fields` 与 `header_fields.Status` 引用 6-pattern union form; 新增独立章节 "Status 字段提取规范 (i18n alignment)" 文档化 6 个模式 + i18n 全角冒号支持 + Negative case
- **SoT**: `aria/skills/state-scanner/references/state-snapshot-schema.md` 第 142-153 行 `_STATUS_PATTERNS` (与 collector 机械等价)
- **触发**: 2026-04-25 Round-2 latent-bug audit P0.1 (catalog `openspec/archive/2026-04-25-round-2-latent-bug-audit-findings/proposal.md`); 教训作为 lint 标准的跨 Skill 第三次应用 (前两次: state-scanner v1.17.2 i18n + v1.17.3 regex-hardening)
- **价值**: 中文项目 (Kairos 等中文 adopter) 用全角冒号或 heading-prefix 形式不再被 validator 误判 Status missing

#### P0.2: audit-engine 报告文件名唯一性

- **File**: `aria/skills/audit-engine/SKILL.md` 第 429 行
- **改动**: 文件名 schema 从 `{checkpoint}-{timestamp}.md` 升级为 `{checkpoint}-R{round}-{timestamp_ms}-{spec_id}-{agent_role}.md`; 加入字段定义表 + 完整示例 + 碰撞防护设计 + 向后兼容 reader 行为
- **碰撞防护**: 4-agent 并行 dispatch (qa-engineer / code-reviewer / backend-architect / tech-lead) 同毫秒落盘不冲突; 旧文件名作为 R1/legacy 仍能被 reader 处理
- **触发**: Round-2 audit P0.2; 历史样本时间戳粒度仅到分钟/秒, strict 模式收敛比较丢 finding
- **价值**: `R_N == R_{N-1}` 收敛判定基础完整, 不再因文件名碰撞丢 agent 输出

### Changed

- 双 doc-only 改动 (无 scripts 修改), 100% 向后兼容

### Migration

- audit-engine 旧文件名 reader 自动归类 R1/legacy, 用户无需手动迁移



### Added

- **state-scanner collector field-extractor 正则鲁棒性补强** (Spec `state-scanner-collector-regex-hardening`, Level 2 patch)
  - **architecture.py** 3 patterns (`Status` / `Last Updated` / `Parent PRD`): 加 heading prefix `(?:#{1,6}\s+)?` + fullwidth colon `[：:]` + optional bold `(?:\*\*)?`. 现在支持所有形式: `**Status**: A` / `**Status**：A` / `## Status: A` / `> **Status**: A` / `## **Status**: A`
  - **forgejo_config.py** 2 patterns: `_FORGEJO_YAML_KEY` 加 fullwidth colon + blockquote prefix; `_FORGEJO_HEADING` 加 blockquote prefix
  - **readme.py** `_VERSION_PAT`: 加 heading prefix + optional bold (i18n fullwidth 已在 v1.17.1 fix)
  - 100% 向后兼容 (regex 字符类 + optional prefix 都是严格超集)
  - 触发: 2026-04-25 主动 latent bug audit (3 个并行 Explore agent dispatch). 复合应用 v1.17.1 anchor narrowness + v1.17.2 i18n fullwidth colon 教训作为 lint 标准

- **9 新单元测试**:
  - `test_architecture.py::TestRegexHardening` (6 tests): fullwidth colon × 3 fields, heading prefix × 3 fields, heading + bold combined, blockquote + fullwidth, baseline regression
  - `test_forgejo_config.py::TestRegexHardening` (2 tests): fullwidth colon + blockquote prefix
  - `test_readme.py::TestRegexHardeningHeading` (1 test): `## Version: v1.2.3` 形式

- **`references/state-snapshot-schema.md`** 新增 architecture / forgejo_config / readme 三段落各加 union form 文档 + Spec ID 引用 (v3.0 SoT 同步)

### Changed

- 3 collector 模块 docstring 注明 i18n + heading hardening Spec 引用
- `state-scanner/SKILL.md` **不变** (mechanical-mode 后 prose 已最小化, 仅指向 schema.md)

### Acceptance verified

- 371/371 stdlib unittest PASS (was 362, +9 net)
- Smoke benchmark: 12/12 (100%) PASS — `aria-plugin-benchmarks/ab-results/2026-04-25-state-scanner-regex-hardening-v1.17.3/`
- Kairos cross-project retest: zero regression (parity preserved, 7/15 stories still resolve)
- 100% backward compatible

### Why patch instead of minor

- 跨 collector 共享 lint rule, 3 文件 ~30 行 regex + 9 unit tests + schema doc
- 实施工时 ~1.5h, 与 Spec 估时一致
- 与 v1.16.2/3/4 + v1.17.1 + v1.17.2 patch 模式一致 (`feedback_smoke_vs_full_ab_benchmark.md`)
- 主动 latent bug audit 路径,无外部 issue 触发

---

## [1.17.2] - 2026-04-25

### Added

- **state-scanner i18n Status 正则增强** (Spec `state-scanner-i18n-status-regex`, Level 2 patch)
  - Patterns 1-4 加 fullwidth colon `[：:]` 字符类 — 中文 IME 默认产生全角冒号 `：` (U+FF1A), 之前仅匹配半角 `:`
  - Pattern 6 NEW: inline blockquote 多 meta 匹配 — `> **优先级**：P0 | **状态**：pending` 中 status 不在行内首键的情形
  - Pattern 5 (table) 已支持 `[：:]`, 不变
  - 100% 向后兼容 (regex 字符类扩展是严格超集)
  - 触发: 2026-04-25 state-scanner-mechanical-enforcement T8 Kairos 跨项目验证发现, Kairos `US-009-tts-voice-clone.md` 用 `> **优先级**：P0 | **里程碑**：M3 | **状态**：pending` 格式被漏检

- **7 新单元测试**:
  - `test_requirements.py::TestI18nStatusRegex` (5 tests): fullwidth colon CN / Kairos US-009 实样 / inline blockquote at-end / inline blockquote middle EN / 负样 prose 不匹配
  - `test_openspec.py` (2 tests): _extract_status 共享模块 i18n 跨 collector 传播验证

- **`references/state-snapshot-schema.md`** 新增 "Status extraction patterns" 表 (6 patterns × Sample) + i18n note. 文档落到 schema.md (v3.0 SoT, AD-SSME-6) 而非 SKILL.md, 避免 mechanical-mode Spec 已消除的 prose-vs-code 重复定义

### Changed

- `collectors/_status.py` 模块 docstring 注明 i18n enhancement Spec 引用 + 6 patterns 设计
- `state-scanner/SKILL.md` **不变** (mechanical-mode 后 Phase 1.5 prose 已最小化, 仅指向 schema.md)

### Acceptance verified

- 362/362 stdlib unittest PASS (was 355, +7 net)
- Smoke regex 测试: 12/12 cases (P1-P5 × halfwidth/fullwidth + P6 NEW + 1 negative prose). 见 `aria-plugin-benchmarks/ab-results/2026-04-25-state-scanner-i18n-v1.17.2/`
- Kairos T8 retest: US-009 `raw_status: null → "pending"` ✅; 7/15 stories 现可解析 (was 0/15)
- 100% backward compatible

### Why patch instead of minor

- 跨 collector 共享模块 (_status.py) 单文件 ~25 行 regex 改动 + tests + schema doc
- 实施工时实测 ~45 min vs Spec 估时 ~1h
- 与 v1.16.2/3/4 + v1.17.1 patch 模式一致 (`feedback_smoke_vs_full_ab_benchmark.md`)
- aria:code-reviewer 单轮 MERGE_NOW + 2 Important + 3 Minor 全数已修

---

## [1.17.1] - 2026-04-25

### Fixed

- **state-scanner readme.py blockquote regex** (Level 1 hygiene patch, 3-agent parallel review)
  - `_VERSION_PAT` 锚点 `^\s*\*\*` 不允许 `>` 字符, 导致 `> **Version**: ...` 形式 (实际 aria/README.md L5 + root README.md 都用此形式) 无法匹配
  - 后果: `readme.submodules.aria.version_match` 自 v1.16.0 起静默 None, 即便版本完全一致
  - 修复: 改为 `^>?\s*\*\*` 与 `architecture.py` 风格一致 (允许可选 blockquote 前缀)
  - 漏测原因: smoke benchmark eval-3 仅验证字段存在, 未验证 truthiness (field-presence-only false-pass pattern)

### Added

- **6 regression tests in `test_readme.py::TestVersionPatternBlockquote`**:
  - blockquote + match 检测
  - blockquote + mismatch 检测
  - 无 prefix 形式 regression baseline
  - blockquote + v-prefix 组合
  - blockquote + 中文 key
  - field-presence-only false-pass guard (catches the v1.17.0 missed-bug pattern)

### Why patch instead of minor

- 单行 collector 正则 fix, 零 API 变更, 零 schema 变更 (Level 1 hygiene)
- 3-agent (backend-architect / qa-engineer / code-reviewer) 并行 1 轮 APPROVE_WITH_NOTES
- v1.17.0 latent bug 不能等到 next minor (`version_match` 已静默错误数月)
- 与 v1.16.2/3/4 patch 模式一致 (`feedback_smoke_vs_full_ab_benchmark.md`)

---

## [1.17.0] - 2026-04-25

### Added — state-scanner v3.0.0 机械化模式 (state-scanner-mechanical-enforcement Spec)

- **Step 0 hard constraint** (SKILL.md L63-95): Phase 1 数据采集只能通过 `python3 scripts/scan.py --output .aria/state-snapshot.json`. AI 不得用 Bash/Grep 逐字段重建状态. 退出码契约 0/10/20/30 (见 schema.md §Exit code consumer contract)
- **17 collectors 包** (`scripts/collectors/`, stdlib-only Python):
  - Phase 0: interrupt
  - Phase 1: git, upm, changes
  - Phase 1.5-1.10: requirements, openspec, architecture, readme, standards, audit
  - Phase 1.11-1.14 (opt-in): custom_checks, sync, multi_remote, issue_scan, forgejo_config
- **JSON snapshot schema v1.0**: 17 顶层字段, source-of-truth = `references/state-snapshot-schema.md`, validator = `scripts/validate_schema_doc.py` 断言 doc/code 一致
- **Canonical normalizer** (T7.0): `scripts/normalize_snapshot.py` (10 rules) + `references/json-diff-normalizer.md`. T7.2 live dogfood DIFF_EXIT=0 (两次 scan.py + normalize 字节级一致)
- **Stdlib unittest test suite** (T6): 215 tests, 1.6s runtime, 0 third-party deps. 9 collectors ≥70% coverage; 6 I/O-heavy <70% (T6.5-followup tracked)
- **Migration guide** (`references/migration-v2.9-to-v3.0.md`): Why / Step 0 contract / D1-D5 / opt-out lifecycle / upgrade checklist / rollback
- **Golden baseline fixture**: `tests/fixtures/reference-snapshot-aria.json` (722 行 normalized snapshot of Aria master 2026-04-25)

### D1-D5 Intentional Divergences (preserved as v2.9 → v3.0 fixes)

- **D1**: `Status: Approved` → `approved` (NOT collapsed to `ready`)
- **D2**: `Status: Reviewed` → `reviewed` (NOT collapsed to `pending`)
- **D3**: `Parent PRD: TBD/(pending)/N/A` → `chain_valid: false` (NOT silently true)
- **D4**: YAML `key: |` block scalar → `None` (NOT literal `"|"`)
- **D5**: `Active/Deprecated/Archived` → 3 distinct states (NOT all `unknown`)

每条都有专门 regression test 守护 (test_openspec/_architecture/_upm).

### Changed — SKILL.md condensed (1178 → 454 lines, -724 net)

- Phase 1.x 14 子阶段 prose 合并为 collector 职责表 (语义委托 schema.md)
- Phase 2 入口断言: snapshot 缺失 / `snapshot_schema_version != "1.0"` 直接 abort
- Step 0 + AI 禁区表 (✅/❌ 矩阵) 强约束机械路径

### Deprecated

- **prose path opt-out** (`.aria/config.json` 设 `state_scanner.mechanical_mode: false`): 仍受支持, 但 v1.18.0 移除 (AD-SSME-5). v1.17.x cycle 监测使用量, 零告警 = 安全移除信号

### Quality Gates Met

- T6 stdlib unittest: **215/215 PASS**, 1.6s
- T7 stability dogfood: **DIFF_EXIT=0** (字节级)
- Smoke benchmark v1.17.0: **35/35 (100%) structural assertions** across 11 ab-suite eval cases (`ab-plugin-benchmarks/ab-results/2026-04-25-state-scanner-v1.17.0/benchmark.md`)
- 8 audit reports across T1-T9 (4-agent × 4-round → 1-agent × 1-round proportionality 实证)
- 9 partial-merge cycles all 4-remote parity 同步

### Migration

升级路径见 `aria/skills/state-scanner/references/migration-v2.9-to-v3.0.md`. TL;DR:
- Python 3.8+ 必需 (AD-SSME-1)
- 添加 `.aria/state-snapshot.json` 到 `.gitignore` (session artifact)
- 跨项目消费者: 从读取 AI narrative 切换为读 `.aria/state-snapshot.json`
- 临时回退: 设 `state_scanner.mechanical_mode: false` (v1.18.0 失效)

---

## [1.16.4] - 2026-04-23

### Added

- **phase-c-integrator C.2.6 — UPM Milestone Sub-progress Append** (Forgejo #22, opt-in)
  - Config `upm.milestone_driven: false` (默认关闭, opt-in 设为 true)
  - 启用时在 C.2.5 push 完成后追加 UPM sub-bullet: `YYYY-MM-DD: {sha} — {title} ({PR_URL})`, `[ ]` → `[~]`
  - 解决 multi-PR cycle (e.g., schema expand-migrate-contract 3 PR) 下 D.1 前的 1-2 周信息盲区
  - phase-d-closer D.1 新增 "Milestone-driven Mode" 子节: 启用时 D.1 只需 finalize (`[~]` → `[x]` + archive 路径)
  - 源于 M1 closeout (2026-04-23) single-D.1 update 85 tasks 实际痛点 + silknode US-074 multi-PR migration 场景
  - standards `phase-c-integration.md` + `phase-d-closure.md` 同步说明

### Fixed

- **aria-dashboard 3 Major bugs** (Forgejo #23)
  - **M1 Archived spec duration "—"**: Created date 5-step fallback chain (frontmatter strict regex → frontmatter loose regex → git log 首次 commit → archive dir 前缀 YYYY-MM-DD → null)
  - **M2 Audit verdict CSS mislabeling**: 增加 `verdict-warning` (黄色, 覆盖 PASS_WITH_*) + `verdict-neutral` (灰色, 未知 verdict), 修正既有 verdict-revise 色彩; 解析优先读 audit-engine frontmatter `verdict:` 字段
  - **M3 无 Carry-forward 可视化**: 新增 `Carry-forward` HTML section, 数据源为 audit-reports frontmatter + proposal Out of Scope, 按 `target_release` 分组, 对 polish-heavy 工作流关键信息补齐
  - **Minor 4-9 延期** 到 v1.17.x (归档 spec 元信息薄 / 双仓库感知 / docs/decisions 展示 / 审计表截断 / spec 链接 / banner fallback)
  - 真实案例 (truffle-hound v0.2.1 dashboard): `PASS_WITH_POLISH` 不再误染红; v0.2.1 carry-forward 10 条不再丢失

### Level 2 Patch Release 说明

涉及 phase-c-integrator + phase-d-closer + aria-dashboard 3 个 Skill 逻辑变更. 延续 smoke benchmark 模式, full AB deferred.

### Related

- v1.16.4 完成 Phase D.1 milestone-driven 支持 + aria-dashboard Major bug cleanup
- 本 session v1.16.1-v1.16.4 累计修复 8 个 Forgejo Issue

---

## [1.16.3] - 2026-04-23

### Fixed

- **state-scanner Phase 1.5 PRD Status 提取 + `prd_draft_blocking` 推荐规则** (Forgejo #18)
  - Phase 1.5 新增 `prd_files[]` schema: `path` / `status` / `linked_stories` / `launch_date`
  - Status 提取复用 v1.16.1 #17 修复的 Pattern 1-5 (heading-aware, case-insensitive)
  - `linked_stories` 扫描 User Story 文件 `parent_prd:` frontmatter 或 `prd-{basename}` 引用
  - 推荐规则新增 `prd_draft_blocking` (priority 5): Draft PRD + linked_stories ≥ 5 → 优先 "review-prd" 而非开发
  - 输出格式新增 ⚠️ 标注, 无 Draft PRD 时 fallback 原格式 (backward-compat)
  - 真实案例 (silknode Phase 3 Commercial Launch): 20 Story 阻塞不再静默

### Documentation

- **OpenSpec 与 Fission-AI upstream 分叉声明** (Forgejo #25, `standards/openspec/*`)
  - `standards/openspec/VALIDATION.md`: 标记 `@openspec/cli` + `validate --sync/--numbering` 为 DEPRECATED, 指向 `aria:audit-engine` 原生 validator
  - `standards/openspec/project.md`: 新增 "与 Fission-AI OpenSpec 的关系" 章节 (6 维对比表 + 4 条不跟随理由 + 3 类选型指南)
  - `standards/openspec/templates/README.md`: 内联引用 project.md 分叉章节
  - 核心陈述: aria 双层任务架构 (proposal.md + tasks.md + detailed-tasks.yaml) 与 upstream delta-based workflow 结构性不兼容, aria 不跟随 upstream
  - Backward-compat: 所有现有 `openspec/changes/*` + `openspec/archive/*` 保持合法

### Level 2 Patch Release 说明

本 patch 涉及 state-scanner Skill 逻辑变更 (新增 schema + rule) → 延续 v1.16.1/v1.16.2 smoke benchmark 模式, full AB deferred.

### Related

- v1.16.1 + v1.16.2 (2026-04-23 同日): #17 regex / #24 命名约定 / #27 change_id validation / #26 checkpoint gate
- v1.16.3 完成 state-scanner Phase 1.5 post-m0 bug 系列 (#17 + #18 两个 sister bug)
- v1.16.3 完成 OpenSpec standards 文档同步 (#24 + #25 两个 sister issue)

---

## [1.16.2] - 2026-04-23

### Fixed

- **audit-engine pre_merge checkpoint 报告完整性 gate** (Forgejo #26)
  - pre_merge audit 运行时新增 Checkpoint Report Completeness Gate
  - 对 `audit.checkpoints.*: "on"` 的每个 checkpoint, 校验 `.aria/audit-reports/{checkpoint}-*.md` 必须存在 (`post_closure` 除外, post-hoc 审计)
  - 缺失时拒绝 pre_merge 通过, 输出 ERROR 附 3 条修复路径
  - 配置 `audit.allow_incomplete_checkpoints: false` (默认) 提供显式豁免, 豁免时强制 `[WARN] incomplete checkpoint gate bypassed: missing={names}` audit trail
  - 与 Forgejo #27 (v1.16.1 修复) 互补: #26 = 横向完整性 (该跑的都跑了), #27 = 纵向真实性 (报告引的都真)
  - 真实案例 (truffle-hound v0.3.0 2026-04-22): Claude + 用户跳过 Phase A, audit 链条静默断, 发版后 state-scanner 才发现

### Level 2 Patch Release 说明

本 patch 涉及 audit-engine 逻辑变更 (新增 gate) → Phase [2] benchmark 覆盖 #26 + #27 联合验证.

### Related

- v1.16.1 (2026-04-23) 同日发布, 含 #17 state-scanner regex + #27 audit-engine change_id validation + #24 openspec 命名约定
- v1.16.2 是 v1.16.1 的 sister-bug 补丁, 同审计肌理完成

---

## [1.16.1] - 2026-04-23

### Fixed

- **state-scanner Phase 1.5 Status heading regex** (Forgejo #17)
  - Pattern 1 放宽为 `^(?:#{1,6}\s+)?Status:\s*(.+)` 支持 Markdown heading 前缀 (`## Status:`)
  - Pattern 3 中文 `状态` 统一为 `^(?:#{1,6}\s+)?\*{0,2}状态\*{0,2}[：:]\s*(.+)` 覆盖 heading + bold + plain
  - 影响: SilkNode 项目 13/77 Story 由 "unknown" 正确识别为实际状态

- **audit-engine change_id 锚点校验** (Forgejo #27)
  - 写盘前新增 Pre-write validation: change_id 必须对应 `openspec/changes/{id}/proposal.md` 或 `openspec/archive/*-{id}/proposal.md`
  - 配置 `audit.allow_dangling_change_ids: false` (默认) 提供显式豁免路径, 豁免时强制记录 `[WARN]` audit trail
  - 与 Forgejo #26 FR-1 (checkpoint 报告完整性 gate, 待修) 互补
  - 真实案例 (truffle-hound v0.3.0 2026-04-22): change_id 从未有 proposal 背书, 两份 audit 报告 dangling reference

### Documentation

- **OpenSpec change id 命名约定** (Forgejo #24, `standards/openspec/templates/README.md`)
  - 新增章节覆盖 5 维度: version 前缀 / topic 串联 / descriptor tail 枚举 / slug 长度 (硬 60, 软 40) / 多 feature 聚合
  - 引用 truffle-hound 真实 drift 样例作对照
  - 为 brainstorm / spec-drafter / state-scanner 消费者提供统一决策锚点

### Level 2 Patch Release 说明

本 patch 豁免自 `/skill-creator` 全量 benchmark (per `feedback_level2_patch_no_benchmark.md`),
但 state-scanner + audit-engine 修改涉及 Skill 逻辑 → 本 session 后续 Phase [2] 补跑这 2 个 Skill 的针对性 benchmark。

### Related

- M1 MVP closeout (aria-2.0-m1-mvp) 同日完成, 归档位置: `openspec/archive/2026-04-23-aria-2.0-m1-mvp/`

---

## [1.16.0] - 2026-04-15

### Added

- **state-scanner Phase 1.13 `scan_submodules` opt-in** (Spec: `state-scanner-submodule-issue-scan`, PR #19)
  - 新增配置项 `state_scanner.issue_scan.scan_submodules` (boolean, 默认 `false`)
  - 启用时递归扫描 `.gitmodules` 中所有 submodule 的 Forgejo/GitHub issues, 每个 submodule 独立 fail-soft
  - 新增 `issue_status.repos[]` 分组视图 + `schema_version` 字段 (v1.0 / v1.1)
  - `items[]` / `open_issues[]` 同步双写, 保持对 v1.0 消费者的向后兼容
  - 支持 meta-repo 模式 (如 Aria 主 repo + aria-plugin / aria-orchestrator / aria-standards submodule)
- **state-scanner Phase 1.13 `stage_timeout_seconds` 自适应**:
  - `scan_submodules=false` → **12s (不变, 向后兼容)**
  - `scan_submodules=true` → `max(20, (N_submodules+1) × api_timeout_seconds)` 按 submodule 数自动扩展
  - 用户显式设置时尊重覆盖值
- **state-scanner cache schema_version 守卫**: reader 识别 pre-v1.1 旧缓存 → 一次性 cold re-fetch, 避免 silent schema corruption

### Changed

- **state-scanner SKILL.md 版本**: 2.9.0 → **2.10.0**
- **state-scanner references/issue-scanning.md 版本**: 1.0.0 → **1.1.0**
- **open_blocker_issues 推荐规则**: 语义升级为跨 repo 聚合 — 任一 repo (主 + submodule) 的 blocker/critical label 触发降级推荐, 扁平化 items[] 聚合

### Backward Compatibility

- **`scan_submodules=false` (默认)** 场景行为与 v1.15.2 字节级一致 — 相同 12s 超时 + 单 repo 扫描 + 相同输出 schema (不含 `repos` 字段)
- **缓存 schema 迁移**: pre-v1.1 缓存文件被识别为 cold cache, 首次 v1.16.0 run 将一次性 re-fetch 所有 repo (无用户干预)
- **输出 schema**: items[] 新增同步写入 open_issues[] 作为别名, v1.0 消费者不受影响

### Related

- Spec: `openspec/changes/state-scanner-submodule-issue-scan/proposal.md` (Level 2 Draft)
- Parent Spec: `state-scanner-issue-awareness` (2026-04-09 archived) — 本 v1.16.0 扩展其 D6 决策, 不否定原决策
- Sister Spec: `state-scanner-mechanical-enforcement` (Draft) — 独立关注"执行纪律", 单一焦点分离
- Benchmark: `aria-plugin-benchmarks/ab-results/2026-04-15-state-scanner-submodule-issue-scan/` (+41.7pp pass rate)

## [1.15.2] - 2026-04-12

### Fixed

- **check_parity.sh shell injection 防护** — Python heredoc 内的 `$REPO` / `$REMOTE` / `$BRANCH` / `$TIMEOUT_SECONDS` 直接注入改为环境变量传参 + 单引号 heredoc (`<<'PYEOF'`), 防止路径含引号/反斜杠/换行时脚本破坏
- **check_parity.sh 死代码清理** — 删除未使用的 TIMEOUT_CMD 变量构造 (L68-86), timeout 检测已在 ls_remote 调用处内联实现

### Changed

- **verify_post_push.py `--max-retries` 注释增强** — 明确指出 max_retries=3 产生 4 总 attempts (1 initial + 3 retries), 避免命名歧义
- **fallback 路径可移植性文档** — state-scanner / phase-c-integrator / sync-detection.md 中的 `test -f aria/skills/...` 统一为 `test -f "${ARIA_PLUGIN_ROOT:-aria}/skills/..."`, 支持跨项目场景 (非 Aria 主项目时通过环境变量指定路径)

### Notes

- v1.15.2 为 Phase B Code Review 遗留 MINOR 项的集中清理, 无功能变更
- Dogfood 闭环完整: v1.15.0 实施 → v1.15.1 timeout 调优 → v1.15.2 cleanup

## [1.15.1] - 2026-04-12

### Fixed

- **git-remote-helper timeout 默认值** (dogfood 发现) — 从 5s 提升为 15s
  - Forgejo SSH over Cloudflare Access 实测 ls-remote ~8s, 5s 默认 4 次 attempt 全部超时
  - `check_parity.sh --timeout` 默认: 5 → 15
  - `verify_post_push.py --timeout` 默认: 5.0 → 15.0
  - `config.state_scanner.multi_remote.timeout_seconds`: 5 → 15
  - `config.phase_c_integrator.multi_remote_push.post_push_verify`: 新增 `timeout_seconds: 15` + `max_per_remote_seconds: 34 → 74`
  - 快速网络可设 `--timeout=5` 回到 v1.15.0 的 34s 上界
- 更新 schema.md / api.md / SKILL.md 中的 per-remote 时间上界描述 (34s → 74s)

### Notes

- v1.15.1 dogfooding 验证: 双仓库 (aria + 主) × 双远程 (origin + github) 全部 match, attempts=1 (15s 足够 1 次命中)

## [1.15.0] - 2026-04-12

### Added

- **git-remote-helper (US-012, Layer 3)** — 新 internal skill, 提供 Git 多远程 parity 检测与 push 验证的共享基础设施
  - `check_parity` 指令块: per-remote SHA 对比 + shallow/detached/未 fetch refs 守卫
  - `push_all_remotes` 指令块: 严格 post-push SHA 验证 (不依赖 "Everything up-to-date" message)
  - `verify_parity_post_push` 指令块: Python 实现指数退避 [0, 2, 4, 8]s, 上界 34s/remote
  - JSON schema canonical source, 跨平台兼容 (timeout/gtimeout/Python wrapper)

- **state-scanner Phase 1.12 多远程扩展 (US-012, Layer 1)** — 原地扩展, 不消耗 D8 配额
  - `sync_status.multi_remote.*` 新字段: 主仓库 + 子模块 per-remote parity
  - `overall_parity` 精确定义: 排除 `ahead` (正常待推送) 和 `unknown` (网络故障)
  - `multi_remote_drift` 推荐规则 (priority 1.35, warning 非阻塞)
  - 向后兼容: `submodules[]` 现有字段保留, `remote_commit` = origin 的 remote_head

- **phase-c-integrator C.2.5 Multi-Remote Push Enforcement (US-012, Layer 2)** — 合并 PR 后自动推送所有远程 + SHA 验证
  - Per-Remote Matrix Gating: 子模块推 X 失败仅阻断主仓库推 X, 其他 remote 不受影响
  - 失败优先级: `read_only_remotes` > `fail_on_partial_push` > 默认阻断
  - 配置: `.aria/config.json` 顶层 `multi_remote.*` + skill 级 null 继承

### Fixed

- **2026-04-12 v1.14.0 发版事故根因修复** — aria 子模块推 origin 但遗漏 GitHub 的场景, 现由 C.2.5 post-push SHA 验证彻底阻断

### Changed

- `branch-manager` 与 `phase-c-integrator` 边界明确: branch-manager 仍仅推 origin (PR 阶段), 多远程语义在 C.2.5 合并后生效

### AB Benchmark

- eval-10 `multi-remote-parity-drift`: Layer 1 多远程漂移检测 (state-scanner)
- eval-11 `submodule-push-github-sync-miss`: Layer 1 本次事件回归测试
- eval-hlp-1~4: Layer 3 helper (parity check / push / verify retry)
- eval-int-1: Layer 2 integrator (多远程合并推送)

## [1.14.0] - 2026-04-12

### Added

- **state-scanner Phase 1.8 扩展 (aria-plugin#9, PR #11)** — README 检查增强
  - 子模块 `aria/README.md` 版本号 vs `plugin.json` 检测
  - Skill 数量一致性 (排除 `user-invocable: false`, 当前 5 个内部 Skill)
  - Skill 列表完整性 (info 级)
  - Plugin badge 版本检测
  - `readme_outdated` 规则扩展: `readme_skill_count_mismatch` + `readme_badge_mismatch`

- **state-scanner Phase 1.14 (aria-plugin#10, PR #11)** — Forgejo 配置检测
  - 检测 Forgejo remote + `CLAUDE.local.md` 配置状态 (missing/incomplete/configured)
  - `forgejo_config_missing` 推荐规则 (priority 1.45, non-blocking)

- **forgejo-sync PRE_CHECK Step 0 (aria-plugin#10, PR #11)** — 主动引导创建 `CLAUDE.local.md`
  - SSH/HTTPS remote URL 解析, owner/repo 推断
  - 用户确认 [y/N] 后创建/追加, 无状态设计

### Fixed

- **Skill 数量修正**: 33+3=36 → 30+5=35 (agent-router, agent-team-audit 为 user-invocable: false)

### AB Benchmark

- 2 新 eval (readme-skill-count-badge + forgejo-config-detection): avg delta +46.7% (POSITIVE)

## [1.13.0] - 2026-04-11

### Added

- **project-analyzer Skill (US-011, PR #8)** — 扫描项目技术栈/框架/工作模式, 输出 project-profile.yaml
  - Glob + Read 识别 7+ 技术栈 (Node.js/Python/Go/Flutter/Rust/Java/C++)
  - monorepo 子包检测, 工具链识别 (CI/CD/ORM/测试)
  - 降级: 无法识别时输出 unknown + 提示手工补充

- **agent-gap-analyzer Skill (US-011, PR #8)** — 对比项目需求 vs Agent capabilities, 输出覆盖度报告
  - capabilities 标签确定性匹配 (非 LLM 解析)
  - capabilities-taxonomy.yaml 同义词规范化
  - match_rate 标签重合率计算

- **agent-creator Skill (US-011, PR #8)** — 基于缺口分析生成项目级 Agent 配置
  - few-shot exemplar 生成 STCO frontmatter + capabilities + body
  - 确认机制: 交互预览 / --dry-run / --confirm
  - 同名覆盖保护 + 5 技术栈模板 (Node.js/Python/Go/Flutter/generic)

- **capabilities 机读字段** — 11 Agent frontmatter 新增 capabilities 标签列表
- **capabilities-taxonomy.yaml** — 54 个标签 + 同义词映射
- **agent-router v1.1.0** — 运行时注入 .aria/agents/ 项目级 Agent (非 Plugin 静态注册)

### AB Benchmark

- 3 新 Skill with/without 对比: avg delta +0.15 (POSITIVE)
  - project-analyzer: +0.00 (baseline 也能分析, Skill 提供标准 schema)
  - agent-gap-analyzer: +0.25 (确定性匹配 vs 主观评分)
  - agent-creator: +0.20 (dry-run + STCO 强制)

## [1.11.2] - 2026-04-11

### Changed

- **STCO Agent Description 模式 (US-010, PR #6)** — 11 Agent description 重写为 Scope-Trigger-Contract-Output 四要素
  - 6 消歧对: tech-lead↔backend-architect, code-reviewer↔qa-engineer, knowledge-manager↔context-manager
  - PromptX 三段式启发, 自然语言投射 (非 Gherkin 语法)

### Added

- **Handoff Contract v1.0 (US-010, PR #6)** — Agent 间结构化上下文传递协议
  - `subagent-driver/references/handoff-contract.md`
  - 预留 `agent_source: plugin|project` 支持 Layer 2 项目级 Agent

### Fixed

- **legal-advisor 三类行为异常 (Aria#10, PR #7)**
  - 新增 Multi-Round Protocol (修复拒绝承认历史立场)
  - 新增 Output Format YAML verdict 模板 (修复格式不遵循)
  - 新增 Critical Constraints "DO NOT write files" (修复未授权文件写入)

## [1.11.1] - 2026-04-10

### Added

- **Dual Delta Reporting Tool** (`aria-plugin-benchmarks/tools/calc_dual_delta.py`)
  定型自 Aria#8 spike (2026-04-10), 从 prototype 升格为正式 reporting 工具.
  - 计算 `internal_delta` + `cross_project_delta` + `inflation_ratio` 的报告工具
  - 支持 3 种 eval_metadata 格式 + 2 种 grading 字段名
  - 通过 `category` 字段 (可选) 区分 aria_convention / generic_capability / behavior_contract assertions
  - **不是 gate**: Rule #6 不变, 仅 informational
  - 集成 `INFLATION_CAP_UPPER=1.0` 守卫, 病理性负 cross 自动 clamp + warning
  - user-friendly 错误处理 (FileNotFoundError / JSONDecodeError / 格式校验)
  - 9 个 pytest unit tests, 包含 cap 分支 + None 分支真实覆盖
- **ASSERTION_CATEGORY_GUIDE.md** (`aria-plugin-benchmarks/`)
  Category 字段标注指南, 3 个 enum 值 + 5 正反例 + 歧义默认规则
- **HISTORICAL_CAVEATS.md** (`aria-plugin-benchmarks/`)
  Skills 的 dual delta 实测数据存档. 透明度补充, 非警告:
  - state-scanner v2.9.0: inflation 4.9% (VALIDATED)
  - commit-msg-generator v2.0.1: inflation 11.3% (MOSTLY VALIDATED)
- **AB_TEST_OPERATIONS.md "Dual Delta Reporting" 章节** — 两步运行示例 + inflation 解读指南 + 非 gate 声明

### Changed

- **aria-plugin**: v1.11.0 → **v1.11.1** (patch release, transparency enhancement)
- CHANGELOG 注明: **无 breaking change**, 无 Rule #6 变更, 无发版门禁变更

### Background (Why only a patch)

Aria#8 原 RCA 基于纸面估算 ("state-scanner ~50% 虚高" / "commit-msg 100% 虚高") 立了 3 个 Level 3 Spec 计划 Rule #6 重构 + Release Gate 2.0 + Escape Valve. Spike (2026-04-10) 实测**证伪原假说**:

- state-scanner v2.9.0 实测 inflation **4.9%** (噪音级别, 非 ~50%)
- commit-msg-generator v2.0.1 实测 inflation **11.3%** (非 100%)
- 3 个 Level 3 Spec 降级为 1 个 Level 2 Spec

因此 v1.11.1 仅包含透明度工具, **不改变任何发版决策**. 见 `docs/analysis/spike-report-2026-04-10.md`.

### Audit Process

两个独立的审计流程都已通过:

1. **post_spec convergence audit** (Phase A.1, 3 rounds, 4 agents):
   - Agents: tech-lead + knowledge-manager + qa-engineer + code-reviewer
   - Round 1: 1 PASS + 3 REVISE (35 findings: 1 CRITICAL + 13 major + 21 minor)
   - Round 2: 4 PASS (3 new minor: km_n1 标签歧义 + qa nf_01/nf_02 test fixture)
   - Round 3: 4 PASS (0 new findings, **严格收敛** ✅)

2. **Phase B.2 Final Review** (code-reviewer 单 agent 两阶段审查):
   - Phase 1 Spec Compliance: PASS (AC1-AC9 全部验证)
   - Phase 2 Quality: PASS (0 critical, 0 important)
   - Final Vote: **PASS, 0 blockers**

### 已知偏差 (non-blocker, 透明度披露)

- **ASSERTION_CATEGORY_GUIDE.md**: 实际 134 行, Spec AC3 原约束 "≤ 100 行".
  超出的 34 行是 "External category_map files" 和 "How to add categories" JSON 示例,
  显著提升文档实用性. code-reviewer Final Review 接受为 **non-blocking**,
  将在 D.2 归档时 Spec AC3 追认上限为 "≤ 140 行".

### Meta-Lesson

`meta_lesson_spike_first`: 数据驱动的量化假说必须 spike-first 实测验证再立 Spec. 本次避免了 ~1600 行无用工作. 已沉淀到 `MEMORY.md` → `feedback_spike_first_for_data_hypotheses.md`.

### References

- Spec: `openspec/changes/benchmark-transparency-enhancement/proposal.md`
- Spike: `docs/analysis/spike-report-2026-04-10.md`
- Parent Issue: Forgejo Aria#8

---

## [1.11.0] - 2026-04-09

### Added

- **state-scanner v2.9.0** — 两个新子阶段扩展状态感知能力 (Forgejo Issue #6)
  - **Phase 1.12 — 本地/远程同步检测** (`state_scanner.sync_check.*`, 默认开启)
    - 主分支 upstream ahead/behind 计算 (修复 upstream 未配置场景 exit ≠ 0)
    - Submodule 四级 fallback 链 (origin/HEAD → ls-remote → config_default → unavailable)
    - 浅克隆检测 (git ≥ 2.15 `--is-shallow-repository` + `.git/shallow` 兼容 fallback)
    - FETCH_HEAD 跨平台时间戳读取 (`git log -1 --format=%cr`)
    - 不主动 `git fetch` (Tier 2 `ls-remote` 5s 超时例外)
    - 新增推荐规则: `submodule_drift` + `branch_behind_upstream` (降级非阻断)
  - **Phase 1.13 — Issue 感知扫描** (`state_scanner.issue_scan.*`, 默认关闭 opt-in)
    - 平台检测 4 级优先级 (显式 config → hostname 映射 → URL 推断 → 兜底)
    - Forgejo + GitHub CLI 适配 (复用 `forgejo` / `gh` wrapper, 不管理 token)
    - IssueItem normalize 映射 (Forgejo `.labels[].name` vs GitHub `.labels[].name`)
    - 启发式关联 US-NNN 和 OpenSpec change 名 (单词边界正则 + URL 保护)
    - 10 个 `fetch_error` 枚举值统一 (network_unavailable / cli_missing / auth_missing / auth_failed / rate_limited / not_found_or_no_access / timeout / platform_unknown / parse_error / unknown)
    - 15 分钟缓存 TTL (`.aria/cache/issues.json`) + 同步 refresh + 旧缓存 fallback
    - 总阶段超时 12s (Forgejo + CF Access TLS 余量) + API 超时 5s
    - 新增推荐规则: `open_blocker_issues` (降级非阻断)
  - **SKILL.md 阶段数量上限规约** (D8): 当前 13/15 阶段，超过 15 必须重构为分组
- **config-loader v2.9** — 13 个新字段 (sync_check 4 + issue_scan 9) 默认值与验证规则
- **references/sync-detection.md** (新建) — Phase 1.12 完整实现逻辑
- **references/issue-scanning.md** (新建) — Phase 1.13 完整实现逻辑

### Changed

- **state-scanner**: v2.8.0 → v2.9.0 (新增 2 个子阶段, 11 → 13)
- **config.template.json**: 新增 `state_scanner.sync_check` 和 `state_scanner.issue_scan` 完整 block
- **.gitignore**: 新增 `.aria/cache/` 和 `.aria/heartbeat-scan.json` 运行时目录/文件
- **Skill 数量**: 33 (state-scanner 功能扩展，非新增 Skill)

### Fixed

- state-scanner 过去无法检测本地与远程的 sync 状态，容易在陈旧代码上做错推荐
- state-scanner 过去无法感知 open issues，用户需手动轮询平台

### Audit Process

- **post_spec 检查点**: 2 轮 convergence 审计 (Round 1 REVISE 22 issues → Round 2 PASS 收敛)
- **审计报告**: `.aria/audit-reports/post_spec-2026-04-09T1240Z.md` + `post_spec-2026-04-09T1315Z.md`
- **OpenSpec 并行发布**:
  - `openspec/changes/state-scanner-remote-sync-check/` (Level 2)
  - `openspec/changes/state-scanner-issue-awareness/` (Level 3)

---

## [1.10.0] - 2026-04-03

### Added

- **aria-dashboard Skill** — 项目进度看板生成器
  - 5 数据解析器: UPM, User Stories, OpenSpec, Audit Reports, AB Benchmark
  - 单文件自包含 HTML 模板 (深色主题, 响应式, 零 CDN)
  - 跨项目兼容: UPM 双格式 (HTML 注释 + YAML 代码块), Story 中英文字段
  - Issue 存储适配器设计 (Git 原生 + GitHub/Forgejo API 双模式)
  - Phase 1 完整看板交付, Phase 2-3 (Issue 提交 + 心跳 Agent) 待实施

### Changed

- **Skills 总数**: 32 → 33 (29 → 30 user-facing)

---

## [1.9.0] - 2026-04-02

### Added

- **audit-engine Skill** — 多轮收敛/挑战审计编排器
  - convergence 模式: 全员讨论 → 结论提取 → 四元组收敛判定
  - challenge 模式: 讨论组/挑战组对抗 → objections resolved 判定
  - 结构化结论 schema `{type, severity, category, scope, summary}`
  - 汇总引擎 (合并 + 去重 + 冲突标记)
  - 振荡检测 + 未收敛三路径降级策略
  - 审计报告生成 (含 Verdict 计算)
  - AB benchmark: delta +0.5 (WITH_BETTER)
- **7 个审计检查点** — 覆盖十步循环全流程
  - 已有升级: post_spec, post_implementation, pre_merge → audit-engine
  - 新增: post_brainstorm, post_planning, mid_implementation, post_closure
- **config-loader 审计兼容层** — experiments.agent_team_audit 自动映射到 audit.*
- **完整审计配置模板** — 11 Agents x 7 检查点默认分组
- **state-scanner v2.7.0** — 审计状态扫描 + adaptive 路由 + audit_unconverged 推荐规则

### Changed

- **Skills 总数**: 29 → 31 (28 → 29 user-facing, 2 → 3 internal: +audit-engine)
- **state-scanner** — 新增 Phase 1.10 审计状态扫描, Phase 4 adaptive 上下文传递
- **config-loader** — 新增 audit 配置块默认值, 旧配置兼容映射

---

## [1.8.0] - 2026-03-27

### Added

- **aria-report Skill** — 向 Aria 维护团队报告 Bug、提交功能建议或提问
  - 三种 Issue 类型: Bug Report / Feature Request / Question
  - 自动收集环境信息 (Plugin 版本、Skills 数量、OS、配置状态)
  - 隐私审查: 提交前必须用户确认完整内容
  - 三级提交路由: Forgejo (内部) → GitHub API → GitHub Pre-filled URL (降级)
  - 目标仓库: Forgejo `10CG/Aria` / GitHub `10CG/aria-plugin`
  - 与 state-scanner、agent-team-audit 集成建议

### Changed

- **Skills 总数**: 28 → 29 (27 → 28 user-facing)

---

## [1.7.2] - 2026-03-20

### Fixed

- **hooks 重复加载错误** — 删除 plugin.json 中的 `"hooks"` 字段和冗余的 `.claude-plugin/hooks.json`。`hooks/hooks.json` 由 Claude Code 自动加载，无需手动引用

---

## [1.7.1] - 2026-03-19

### Fixed

- **hooks.json 路径解析** — `plugin.json` 中的 hooks 路径从 `./hooks/hooks.json` 改为 `./hooks.json`，hooks.json 移至 `.claude-plugin/` 目录，修复 Claude Code 无法找到 hooks 配置的问题
- **hooks.json 格式修正** — 添加 plugin 专用 `"hooks"` 包装对象和 `"matcher"` 字段

---

## [1.7.0] - 2026-03-19

### Added

- **项目级配置基础设施** (`.aria/config.json`)
  - 新增 `config-loader` 内部 Skill — 统一配置加载、验证、默认值合并
  - `config.template.json` 模板文件，含完整 schema 注释
  - 6 个核心 Skills 集成配置读取 (state-scanner, workflow-runner, tdd-enforcer, branch-finisher, phase-c-integrator, phase-b-developer)
  - 配置优先级: `.aria/config.json` > `.claude/tdd-config.json` > Skill 默认值
- **state-scanner README 同步检查** (阶段 1.8)
  - 检测 README.md 版本号与 VERSION/plugin.json 是否一致
  - 检测最后更新日期与 CHANGELOG 最新条目是否一致
  - 新增推荐规则: `readme_outdated` (优先级 1.3)
- **state-scanner 插件依赖检测** (阶段 1.9)
  - 三状态检测: 无条目 / 未初始化 / 正常
  - 新增推荐规则: `standards_missing` (优先级 1.4, 建议性, 非阻塞)
- **Agent Team 集体审计** (实验功能, 默认关闭)
  - 新增 `agent-team-audit` Skill (experimental)
  - 三个审计触发点: pre_merge, post_implementation, post_spec
  - Verdict 系统: PASS / PASS_WITH_WARNINGS / FAIL
  - 问题去重算法 (category + affected_file)
  - 并发控制: max 2 parallel agents, 120s/300s 超时
  - 集成到 phase-c-integrator (pre_merge) 和 phase-b-developer (post_implementation)

### Changed

- **state-scanner** v2.6.0 — 新增配置加载、README 同步、标准依赖检测
- **RECOMMENDATION_RULES.md** v2.6.0 — 新增 readme_outdated + standards_missing 规则和检测方法
- **.gitignore** — 新增 `.aria/` 运行时文件排除

### Technical Debt (记录)

- state-scanner 阶段号膨胀 (1.0 到 1.9)
- `.claude/tdd-config.json` 与 `.aria/config.json` 长期并存需统一

---

## [1.6.0] - 2026-03-18

### Added

- **workflow-runner auto-proceed 模式** - Phase 间自动推进，减少手动确认步骤
  - 工作流状态持久化 (`.aria/workflow-state.json`)
  - Gate 1 (Spec 审批) 和 Gate 2 (Main Merge) 不可跳过
  - 失败时自动回退到手动模式
- **state-scanner 置信度评分** - 基于三维模型 (信号清晰度/风险等级/可逆性) 量化推荐可信度
  - 高置信度 (>90%) + auto_proceed 时可自动执行 (commit_only/quick_fix/doc_only)
  - 审计日志记录所有自动执行操作
- **SessionStart 中断恢复** - 检测未完成工作流并提示恢复/放弃/检查

### Changed

- **state-scanner** v2.5.0 - 新增置信度评分、自动执行策略、中断检测
- **workflow-runner** - 新增 auto-proceed 模式、状态持久化、Gate 强制机制

### Fixed

- **state-scanner** - 修复置信度评分导致编号选项格式回归的问题
  - 强制默认行为: 必须展示编号选项并等待用户选择
  - 自动执行仅在 `.aria/config.json` 明确配置时触发

### AB Test Verification

- state-scanner: delta +0.165 (WITH_BETTER) — 修复后验证通过
- workflow-runner: delta +0.33 (WITH_BETTER) — 新功能验证通过
- 基线数据: aria-plugin-benchmarks/ab-results/2026-03-18-verification/

---

## [1.5.1] - 2026-02-08

### Fixed

- **state-scanner OpenSpec 检测逻辑** - 修复只扫描 changes 目录，未扫描 archive 目录的问题
  - 新增 `openspec/archive/` 目录扫描支持
  - 明确区分 `standards/openspec/` (格式定义库) 和项目 `openspec/` (工作区)
  - 新增待归档 Spec 检测 (Status=Complete 但仍在 changes/)
  - 新增 OpenSpec 状态输出格式（活跃变更、已归档、待归档）

---

## [1.5.0] - 2026-02-08

### Added

- **openspec-archive Skill** - 归档已完成的 OpenSpec 变更
  - 自动验证 Spec 完成状态
  - 执行 openspec archive CLI 命令
  - **自动修正 CLI 归档位置 bug** (openspec/changes/archive/ → openspec/archive/)
  - 清理空目录并验证最终结果
  - 更新 phase-d-closer 引用新的 openspec-archive skill

### Changed

- **Cloudflare Access 自动处理重构** - 彻底解决 AI 不自动使用 CF Access 配置的问题
  - 新增 `FORGEJO_API_PRE_CHECK.md` - 统一的前置检查规范，作为所有 Forgejo API 调用的唯一真理来源
  - **branch-manager/SKILL.md** - 将前置检查嵌入执行流程 C.2.3，不再作为文档说明
  - **forgejo-sync/SKILL.md** - 引用统一检查规范文档
  - **phase-c-integrator/SKILL.md** - 更新引用统一规范

### Design Philosophy

```yaml
v1.4.1 问题:
  - 检查规则放在文档章节，AI 需要主动理解
  - 配置在 forgejo-sync，但 PR 创建在 branch-manager
  - 没有强制执行点

v1.5.0 解决方案:
  - 创建统一的 FORGEJO_API_PRE_CHECK.md
  - 检查规则嵌入执行流程步骤中
  - AI 按步骤执行时强制检查
  - 所有 Skills 引用同一规范
```

### Fixed

- **AI 自动检测 Cloudflare Access** - 前置检查成为执行流程的一部分，AI 必须执行

---

## [1.4.1] - 2026-02-07

### Added

- **Cloudflare Access AI 自动处理** - AI 主动识别和处理 Forgejo 的 Cloudflare Access 保护
  - 新增 `cloudflare_access` 配置项 - 控制 AI 是否使用 CF Access 模式
  - 新增 `API_CALL_PATTERN.md` - 统一的 Forgejo API 调用模式文档
  - AI 执行前检查规则 - API 调用前自动检测 `cloudflare_access.enabled`
  - 错误自动检测 - API 返回 403/CF 错误时自动提示配置
  - 自动配置提示模板 - 检测到 CF 保护时输出配置示例

### Changed

- **forgejo-sync SKILL.md** - 新增 "AI 执行前检查 (不可协商规则)" 章节
- **branch-manager SKILL.md** - 更新 Forgejo API 调用，支持 CF Access 头部
- **phase-c-integrator SKILL.md** - 添加 Cloudflare Access 引用
- **forgejo-sync 规范 (standards)** - 新增 Cloudflare Access 支持要求

---

## [1.4.0] - 2026-02-07

### Added

- **两阶段代码审查** - Superpowers 风格的代码审查机制
  - 新增 `aria:code-reviewer` Agent - 执行 Phase 1 (规范合规性) + Phase 2 (代码质量) 检查
  - 新增 `requesting-code-review` Skill - 用户可调用入口，自动填充模板并启动审查
  - **subagent-driver** 集成两阶段审查 - 新增 `enable_two_phase` 参数 (默认: true)
  - 审查结果分类: Critical (必须修复) / Important (应该修复) / Minor (建议修复)
  - 支持无计划降级模式 - 无 detailed-tasks.yaml 时仅执行 Phase 2
  - 中英双语支持 - 审查结果可用中文或英文输出
  - 7 个完整示例场景 - 覆盖 PASS/FAIL/WARN/Fallback/分批/调用等场景

### Changed

- **subagent-driver** v1.3.0
  - 新增 `enable_two_phase` 参数控制两阶段审查开关
  - 新增两阶段审查流程图和文档说明
  - 审查模式对比: 传统模式 vs 两阶段模式

- **Skills 总数**: 25 → 26
- **Agents 总数**: 10 → 11

### Design Philosophy

```yaml
两阶段代码审查:
  Phase 1: 规范合规性检查 (Specification Compliance)
    - 验证实现与计划一致
    - 检查功能完整性
    - 检测范围变更
    - 阻塞性: FAIL 终止审查

  Phase 2: 代码质量检查 (Code Quality)
    - 检查代码风格
    - 检查测试覆盖
    - 检查安全性
    - 检查架构设计
    - 阻塞性: 仅 Critical 阻塞

参考实现:
  - obra/superpowers requesting-code-review
  - Superpowers Code Review 最佳实践
```

## [1.3.2] - 2026-02-06

### Changed

- **brainstorm** - v2.0.0 重大重构：基于 Superpowers 最佳实践简化对话流程
  - 移除复杂的 6 状态机 (INIT/CLARIFY/EXPLORE/CONVERGE/SUMMARY/COMPLETE)
  - 采用简洁的 3 阶段流程 (Understanding → Exploring → Presenting)
  - 新增"不可协商规则"强制对话控制
  - SKILL.md 精简 (357 → 262 行, -27%)
  - 新增 `references/principles.md` - 核心原则详解
  - 新增 `references/question-patterns.md` - 提问模式库

### Fixed

- **brainstorm** - 修复 AI 跳过对话直接生成 User Stories 的问题
  - 添加"每次只能问 1 个问题"强制约束
  - 添加"禁止一次性生成所有 User Stories"规则
  - 添加"分段验证"机制 (200-300 词/段)

## [1.3.1] - 2026-02-06

### Fixed

- **state-scanner** - 修复 Windows 环境下 Bash 命令兼容性问题
  - Claude Code 在 Windows 上使用 Git Bash/WSL，而非 Windows CMD
  - 添加跨平台命令对照表 (正确/错误语法对比)
  - 新增 `references/cross-platform-commands.md` 详细参考文档
  - 采用 Progressive Disclosure 最佳实践 (SKILL.md 精简至 1,362 词)

### Changed

- **state-scanner** v2.3.0
  - 精简 SKILL.md 中的实现注意事项章节
  - 将详细命令示例移至 references/cross-platform-commands.md
  - 更新相关文档章节结构，分类更清晰

## [1.3.0] - 2026-02-06

### Changed

- **版本规范化** - 统一所有配置文件版本信息
  - 更新 `marketplace.json` 版本: 1.1.1 → 1.3.0
  - 更新 `hooks.json` 版本: 1.1.0 → 1.3.0
  - 新增 `VERSION` 文件作为人类可读版本快照
  - Skills 数量: 24 → 25

- **tdd-enforcer** - v2.0 重大重构：从代码驱动设计改为**文档驱动设计**
  - 参考 Superpowers 的实现方式，AI 读取文档理解并执行 TDD 规则
  - 移除所有 Python 实现文件 (17+ 模块: test_runners/, validators/, hooks/, tests/)
  - 重写 SKILL.md (798 → 355 行)，采用 Progressive Disclosure 架构
  - 新增 references/ 目录包含 4 个详细参考文档
  - 配置格式变更: `strict_mode` → `strictness` (advisory|strict|superpowers)

- **brainstorm** - v1.1.0 结构优化完成
  - SKILL.md 优化 (1723 → 357 行, -79%)
  - 完整实现 Phase 1-4 核心框架

### Removed

- tdd-enforcer Python 实现:
  - `cache.py`, `config.py`, `diff_analyzer.py`
  - `state_persistence.py`, `state_tracker.py`
  - `test_runners/`, `validators/`, `hooks/`, `tests/` 目录

### Design Philosophy

```yaml
v1.x (错误):
  问题: 把 Skill 当作 Python 包来开发
  - 创建大量 Python 模块
  - 实现复杂的类继承结构
  - 编写单元测试
  根本问题: Claude Code 不会导入执行这些 Python 代码

v2.0 (正确):
  方案: 参考 Superpowers，文档驱动设计
  - SKILL.md 描述工作流
  - AI 读取并理解流程
  - AI 按流程执行检查
  优势: 符合 Agent Skills 设计原则
```

## [1.2.0] - 2026-02-05

### Added

- **brainstorm** Skill - AI-DDD 协作思考引擎，通过多轮对话澄清需求、记录设计决策
  - 三种工作模式: `problem` (问题空间探索), `requirements` (需求分解), `technical` (技术方案设计)
  - 对话状态机: INIT → CLARIFY → EXPLORE → CONVERGE → SUMMARY → COMPLETE
  - 决策记录系统: 结构化记录"为什么选 A 而非 B"
  - 约束管理: 支持 business/technical/team 三类约束
  - 与 state-scanner/spec-drafter 深度集成

- **state-scanner 增强** - 新增头脑风暴推荐规则
  - `fuzziness_requirement`: 检测模糊需求，推荐 problem 模式
  - `missing_prd`: 复杂功能变更，推荐创建 PRD
  - `prd_refinement`: PRD 需要细化，推荐 requirements 模式
  - `tech_design_needed`: 有就绪 Story 无 OpenSpec，推荐 technical 模式

- **spec-drafter 增强** - 内置头脑风暴流程
  - PRD 创建时自动触发 requirements 模式
  - OpenSpec 创建时自动触发 technical 模式
  - 基于讨论结果预填充 proposal.md
  - 决策引用系统，支持完整追溯链

### Changed

- **workflow-runner** - 新增 A.0.5 步骤 (问题空间头脑风暴)
- **Skills 总数**: 24 → 25
- **Progressive Disclosure**: brainstorm SKILL.md 采用三层加载架构 (357 行主文件 + 按需引用)

### Fixed

- 优化 SKILL.md 文件大小 (1723 → 357 行, -79%)，符合最佳实践

## [1.1.1] - 2026-01-28

### Fixed

- **Skills 调用链配置优化** - 修复 `disable-model-invocation` 配置可能阻断 skill-to-skill 嵌套调用的问题

### Changed

- 采用分层控制策略，所有 24 个 skills 显式配置 `disable-model-invocation` 参数
- **入口层 (3个)** - 保持 `disable-model-invocation: true`
  - `workflow-runner` - 十步循环总入口
  - `api-doc-generator` - 独立功能，需用户指定框架
  - `arch-scaffolder` - 独立功能，需用户指定 PRD 路径
- **功能层 (21个)** - 改为 `disable-model-invocation: false`，允许被其他 skills 调用
  - Phase 阶段: phase-a-planner, phase-b-developer, phase-c-integrator, phase-d-closer
  - 核心功能: spec-drafter, task-planner, branch-manager, subagent-driver, commit-msg-generator, progress-updater, arch-update, branch-finisher, strategic-commit-orchestrator
  - 验证/扫描: state-scanner, requirements-validator, tdd-enforcer
  - 同步/搜索: forgejo-sync, requirements-sync, arch-search
  - 内部工具: agent-router, arch-common
- `agent-router` 和 `arch-common` 设置 `user-invocable: false`（内部工具，用户不需要直接调用）

## [1.1.0] - 2026-01-26

### Added

- 初始版本发布
- 24 个 Skills
- 10 个 Agents
- Hooks 系统 (SessionStart, SessionEnd, PreToolUse)
