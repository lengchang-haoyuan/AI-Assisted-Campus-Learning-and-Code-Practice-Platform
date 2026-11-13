# 第四阶段：项目规划候选与采纳设计

> 公开整理版：原文中的验收数量、机器状态和实验结果均为历史记录，不代表本次验证。复现需自行准备账号、数据库与环境；未收录的内部附件已标注。


核对日期：2026-11-10。状态：已按确认方案实施。新规划使用 candidate-v1，生成时不写正式资料；历史运行保持原解释。相关 31 项测试通过，未做真实 MySQL 或浏览器端到端验收。

## 1. 要解决的问题

学生点击运行需求分析、技术选型或架构设计时，应先得到可查看的建议，选择采纳后才修改正式资料。下游分析仍需读取上游建议，不能为了延迟写回而切断节点依赖。

旧版链路：引擎合并节点输出 → complete_node 写项目 Context 和核心项目字段。

新版链路：引擎在运行内合并候选 → complete_node 仅保存运行结果 → 下游读取运行内 Context → 完成时校验正式基线 → 学生选择字段 → adopt 接口单事务写回。

- 合并与调用：[backend/app/workflow/engine.py:286](../../backend/app/workflow/engine.py#L286)。
- 正式写回：[backend/app/repositories/workflow_execution.py:259](../../backend/app/repositories/workflow_execution.py#L259)。
- 完成版本校验：[backend/app/repositories/workflow_execution.py:316](../../backend/app/repositories/workflow_execution.py#L316)。
- 现有候选界面：[frontend/src/components/ProjectContextCandidates.vue:23](../../frontend/src/components/ProjectContextCandidates.vue#L23)。
- 现有节点写接口只有 expected_version / values：[backend/app/schemas/project_context.py:44](../../backend/app/schemas/project_context.py#L44)。服务端校验节点权限与资料版本，但没有从所选运行结果重新构造候选：[backend/app/services/project_context.py:247](../../backend/app/services/project_context.py#L247)。

因此现有候选面板可以复用，现有写接口不能直接等同于“可信来源采纳”。

## 2. 已实施的最小方案

保留 DAG、固定实践状态机及现有 Agent。只改三个规划节点的结果处理，不引入审批平台、人工等待节点或额外模型调用。

| 数据 | 用途 | 保存方式建议 |
|---|---|---|
| 正式 Context | 学生认可的项目资料 | 继续使用 projects.context_data |
| 运行基线 | 本次规划基于哪个正式版本 | 保留 WorkflowRun.context_snapshot 的初始快照含义 |
| 运行内 Context | 让下游看到上游候选 | 引擎内存中传递；运行结果继续保存到 AIResult |
| 候选来源 | 找到具体运行、节点、请求、结果 | 使用已有 run/request/node 关联；服务端解析已保存结果 |

正式版本与运行内版本必须分开。complete_node 和 finish_run 校验运行开始时的正式基线，不再把运行内每次合并产生的版本当成正式版本。节点“AI 运行完成”仅代表生成结束，不代表已采纳。

首版采用保守规则：完整成功的规划运行才可采纳；失败运行结果可查看，不采纳。新候选模式下重新生成规划时完整运行所需规划链，不跨旧运行拼接未采纳结果。“继续未完成节点”对规划链的行为需要同步调整并明示；不能静默沿用现在依赖正式写回的续跑语义。教学帮助继续保持按需调用。

## 3. 页面行为

1. 运行结束：展示“规划建议已生成，项目资料尚未更改”。
2. 候选面板：展示正式值、候选值、对应运行和请求，默认不勾选。
3. 学生选择字段并采纳；合并规则沿用现有 ContextManager，架构对象的原有键可能保留，差异预览要显示合并后的值。
4. 采纳成功：刷新项目资料与受影响节点；不自动重跑模型。
5. 基线或图版本变化：提示候选已过期，需要重新生成；不能只关闭前端按钮。

为控制实现规模，首版一次提交完成该运行所选字段的采纳。后续想选另一组字段，应重新生成；不建设跨版本多次部分采纳状态机。下游建议可能依赖未采纳的上游字段，面板需显示依赖前提，由学生明确决定是否同时采纳。

## 4. 已实施接口

已新增专用采纳动作，保留旧节点 Context 写接口原有含义；候选面板改用专用采纳接口。

已新增路径：`POST /api/v1/workflows/{workflow_id}/runs/{run_id}/adopt`。

请求载荷：`expected_context_version`、`expected_workflow_version`、`selections`（request_id 与所选字段名列表）。客户端不发送候选值；服务端从该运行的成功结果读取并映射，只允许该节点可写字段。

服务端顺序：锁定所属项目和图 → 校验归属、正式基线、图版本和完整成功状态 → 校验请求属于该运行及对应节点 → 按执行顺序合并所选结果 → 一次事务更新正式 Context、核心字段与受影响节点状态 → 返回更新后的 Context。

已采纳标记与资料写回同事务保存；重复采纳拒绝并提示刷新，不增加幂等表。并发依赖项目锁和版本校验，本轮未做真实数据库并发实测。若合并后无变化则返回无变化，不伪造新的版本。旧运行不回溯撤销写回，也不包装成尚未采纳的候选。

未新增表或数据库迁移。已有 WorkflowRun.context_snapshot 新增 planning 元数据：mode、workflow_version；采纳后保存 adopted、adopted_context_version 与 selections。原快照字段保留，解析项目 Context 时排除 planning。响应增加 planning_mode、workflow_version、adopted；无标记旧运行只读回顾。

## 5. 实际代码范围

| 范围 | 必要修改 |
|---|---|
| workflow/engine.py | 正式基线与运行内 Context 分离；规划续跑策略 |
| repositories/workflow_execution.py | 完成节点不写正式资料；按基线校验结束 |
| services/project_context.py | 来源验证、字段映射、单事务采纳，复用现有合并和失效规则 |
| api/v1/project_context.py、schemas/project_context.py | 增加专用采纳请求，返回原 ProjectContextMutationResponse |
| 前端 api/types、ProjectContextCandidates.vue | 来源引用提交、合并差异、基线和新旧运行提示 |
| Workflow 执行面板 | 显示生成与采纳区别，解释规划重跑范围 |

## 6. 必要验收，限制为三组

1. 串联：需求→技术→架构正常生成，下游使用上游候选，正式资料在采纳前保持不变。
2. 采纳：选择字段后只更新所选内容及应有的失效状态，不额外调用模型。
3. 版本与来源：过期候选或不属于该运行的请求被拒绝；旧运行继续可读。

优先使用已有 Fake 测试设施，不跑付费模型评测，不新增大规模防御性矩阵。以上使用现有内存/Fake 测试设施验收。三个相关模块共 31 项通过；新增三条必要回归覆盖采纳 API、来源/版本拒绝、实际完成仓储方法不写正式 Context。无真实模型调用。

## 7. 实施结果与边界

用户已确认新增采纳接口、运行 JSON 语义和规划图完整重跑。已实施上述方案，未新增依赖、表、迁移或模型调用。

候选面板按运行集中显示，字段重复时使用最后一次有效结果；可一次选择多个节点的字段。只采纳学生选择的字段，未选字段不写回，不自动再次调用模型。采纳后如需另一组字段需重新生成。

教学节点独立图仍使用原按需运行行为；含规划节点的混合图完整重跑，运行面板已提示用量。未实现人工等待节点、条件分支或全部提示历史。

本轮验证使用内存仓储、Fake Provider 和 ASGI 请求；真实 MySQL 事务、浏览器布局与实际模型建议质量未验收。
