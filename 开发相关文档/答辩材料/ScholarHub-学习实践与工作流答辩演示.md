# 第五阶段：学习实践与工作流答辩演示

> 公开整理版：原文中的验收数量、机器状态和实验结果均为历史记录，不代表本次验证。复现需自行准备账号、数据库与环境；未收录的内部附件已标注。


更新日期：2026-11-10。依据当前工作区和前三阶段验证记录整理。第四阶段候选采纳已实现并通过相关内存/Fake 测试；下述页面演示是操作路线，不是本轮浏览器实测记录。

## 1. 先说清项目定位

“系统以学习实践与行为分析为主线。学生可以独立提交代码，也可以按需请求 AI 提示、讲解和静态评审；项目规划编排组织需求、技术选型与架构分析；Spark 对已有学习过程记录做离线分析。”

AI 运行成功、本人审阅结束、实际代码测试通过和教师确认各有含义。当前平台不执行固定实践中的学生代码；本人结束不是正确性或能力认证。

## 2. 演示准备与端口

从项目根目录运行现有 `一键启动.cmd`。前端 http://127.0.0.1:5173/login，后端文档 http://127.0.0.1:8000/docs。启动脚本固定使用 5173 / 8000，检查占用并使用 strictPort，依据 [scripts/Start-ScholarHub.ps1:20](../../scripts/Start-ScholarHub.ps1#L20)。本轮未启动服务，地址不是当前在线状态证明。

使用本人的演示项目，先在项目准备保存一致的资料。不要现场执行迁移、清库或重建 Spark 批次。AI 演示需已有可用配置；没有时展示已保存记录，并说明它是历史结果。创建实践和无 AI 通路无需发起模型请求。

## 3. 演示一：不用 AI 完成一次练习（约 2 分钟）

入口：项目准备 `/projects/:id/ai` → “进入示例练习” → `/projects/:id/practice`。

1. 说明这是所有项目共用的固定 Python CSV 示例，非按项目即时生成题目。
2. 创建实践，阅读任务与公开参考，勾选“我已阅读”，点“已阅读，开始实现”。
3. 输入准备好的函数代码，输出 JSON 和自测声明可选，保存为新的提交。
4. 查看材料，勾选本人审阅，结束实践。不要点击任何 AI 按钮。

讲解调用链：前端 availableActions 开放 confirm → act → usePracticeWorkbench.action → api/practice → PracticeService.action → _local_action 从 understand/ready 转到 implement/waiting_submission。提交由 submit_attempt 创建 attempt；最后 confirm 记录本人确认。

| 老师问什么 | 打开哪里 |
|---|---|
| 为什么现在不必先用 AI？ | [frontend/src/domain/practice.ts:14](../../frontend/src/domain/practice.ts#L14)；[backend/app/services/practice.py:331](../../backend/app/services/practice.py#L331) |
| 保存代码在哪里？ | [backend/app/services/practice.py:95](../../backend/app/services/practice.py#L95) |
| 完成的判断依据是什么？ | [backend/app/services/practice.py:397](../../backend/app/services/practice.py#L397) |
| 有验证吗？ | [backend/tests/test_practice_submission.py:173](../../backend/tests/test_practice_submission.py#L173)：新建到结束的模型请求数为零 |

## 4. 演示二：帮助与修改对应（约 3 分钟）

新建另一会话，保存第一版。可用“把 duration=0 当成缺失值”的代码作为自查例子。根据实际困难任选提示、讲解或静态评审，不需要全点。

拿到建议后，自行用空值、0、非法文本检查，修改并保存第二版。在“我的提交过程”中切换第一版与第二版，观察时间、当前/历史标记、各版本自己的静态评审。旧材料明确标为历史，不能用来判断第二版。

代码：[frontend/src/views/PracticeWorkbenchView.vue:105](../../frontend/src/views/PracticeWorkbenchView.vue#L105)；[frontend/src/components/PracticeFeedbackPanel.vue:17](../../frontend/src/components/PracticeFeedbackPanel.vue#L17)；[frontend/src/composables/usePracticeWorkbench.ts:101](../../frontend/src/composables/usePracticeWorkbench.ts#L101)。

现有接口提供每次提交的静态评审和最近一次提示/讲解，不提供全部提示历史；新提交后旧提示不在该页面组成完整历史链。不得演示或宣称“所有帮助均有完整时间线”。页面也没有自动代码 diff，版本变化通过选择代码查看。

## 5. 演示三：项目规划工作流（约 2 分钟）

入口：项目内“项目规划编排（高级）”或导航“更多”。打开已有需求分析→技术选型→架构设计节点图，讲节点配置、连线、运行记录与结果。

源码链：[backend/app/workflow/engine.py:475](../../backend/app/workflow/engine.py#L475) 拓扑规划 → Agent 生成结果 → [backend/app/workflow/engine.py:286](../../backend/app/workflow/engine.py#L286) 合并上下文 → [backend/app/repositories/workflow_execution.py:192](../../backend/app/repositories/workflow_execution.py#L192) 保存。

新版行为：规划运行仅生成候选，下游仍可读取上游建议。生成后返回项目准备，展开“AI 候选与字段差异”，选择刚完成的运行，查看字段来源和“采纳后”值，勾选全部需要的字段并采纳，再查看正式资料变化。含规划节点的图每次完整重跑，可能再次产生模型用量。

老师问“采纳代码在哪里”：backend/app/services/project_context.py 的 adopt_planning 从服务端结果读取值，校验来源和版本，再复用 ContextManager 合并；接口为 POST /api/v1/workflows/{workflow_id}/runs/{run_id}/adopt。

旧运行可能已经自动写回，只供回顾；本次没有回溯撤销历史资料。方案说明见同目录《ScholarHub-项目规划候选采纳设计》。

当前图不是人工教学流程：不能在图运行中等待学生提交再恢复，也不执行条件边。学生实践由 PracticeSession 承载。

## 6. 演示四：离线过程分析（约 2 分钟）

进入 `/offline-analytics`，选择已有已发布批次，展示统计窗口、批次来源及已有指标。刷新页面只是读取批次，不会运行 Spark。

处理入口：[analytics/spark_job.py:1](../../analytics/spark_job.py#L1)；实践过程 SQL：[analytics/practice_process.sql:1](../../analytics/practice_process.sql#L1)；页面：[frontend/src/views/OfflineAnalyticsView.vue:1](../../frontend/src/views/OfflineAnalyticsView.vue#L1)。

学习记录、实践事件与固定快照为分析提供输入，不代表所有用户操作即时同步进当前批次。次数、时长属于行为指标，不直接证明学习效果。当前 local[2] 是本地执行方式，不是多节点集群。

## 7. 常见追问短答

- 工作流为什么存在？用于组织相互依赖的项目分析，记录运行来源；普通练习不用先画图。
- 为什么保留两套流程？DAG 负责自动分析，实践会话负责学生提交与确认，执行节奏不同。
- AI 能判断代码正确吗？当前提供静态建议；声明输出核对也不等于执行代码。
- 学生怎么避免依赖 AI？允许完整无 AI 路径，提示、讲解、评审按需使用；是否提升学习能力还需要教学评价。
- 旧建议会不会作用到新代码？静态评审按 attempt 绑定，旧版本只读，新动作针对当前提交；界面标注版本。
- 第四阶段完成了吗？新规划候选采纳已实现，旧记录保留；真实数据库和浏览器完整演示仍需现场验证。

## 8. 验证证据与状态

| 项目 | 证据 | 状态 |
|---|---|---|
| 第一阶段入口与文案 | docs/ai-worklogs/reports/20261110-学习入口与功能定位.md | 已修改，类型检查与构建通过 |
| 第二阶段无 AI 通路 | docs/ai-worklogs/reports/20261110-无AI实践通路.md | 已修改，相关 36 项内存/Fake 测试通过，含新增零调用主路径 |
| 第三阶段版本展示 | docs/ai-worklogs/reports/20261110-提交与AI帮助展示.md | 已修改，类型检查与构建通过 |
| 第四阶段候选采纳 | docs/ai-worklogs/reports/20261110-规划候选采纳实现.md | 已实现，相关 31 项内存/Fake 测试及前端构建通过 |
| 本文四段演示 | 本轮源码定位 | 尚未进行浏览器完整演示验收 |

前三阶段结果沿用该阶段记录。第四阶段本轮执行了相关自动化测试和构建，未执行真实数据库或付费模型验证。
