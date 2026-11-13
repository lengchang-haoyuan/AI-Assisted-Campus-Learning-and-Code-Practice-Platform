# ScholarHub 代码重点段、功能定位与端口指南

> 公开整理版：原文中的验收数量、机器状态和实验结果均为历史记录，不代表本次验证。复现需自行准备账号、数据库与环境；未收录的内部附件已标注。


核对日期：2026-11-08。源码基线：`40c6801` 加当前工作区未提交内容。本文按当前实现讲解；行号用于本次答辩准备，后续修改后优先按函数名重新定位。

> 2026-11-10 补充：前三阶段已调整入口、打通无 AI 实践路径并增加提交版本展示。最新演示与代码定位见 [学习实践与工作流答辩演示](ScholarHub-学习实践与工作流答辩演示.md)；[候选采纳设计与实现](ScholarHub-项目规划候选采纳设计.md)已落地：新规划先生成候选，学生采纳后写回；旧运行保留历史语义。

## 1. 先掌握项目全貌

这是一个 Vue 3 + TypeScript 前端、FastAPI + SQLAlchemy 后端、MySQL 持久化的校园学习平台。它包含项目管理、个人学习计划与记录、校园教学与反馈、社区作品、AI 辅助实践和工作流，以及 PySpark 离线学习行为分析。

答辩主线建议：**学生产生学习记录和实践事件 → 固定快照 → Spark 清洗、关联和汇总 → 后端发布分析批次 → 前端图表展示 → 用户审阅建议并转为任务。** 这是功能与源码的学习顺序，不代表全部环节已经自动串联。

必须分清五件事：

1. `/analytics` 是在线统计与学习报告页面；`/offline-analytics` 才是离线 Spark 批次展示页面。
2. `/workspace` 与 `/learning` 是不同操作入口，但会使用相同的任务、学习记录等底层模型，并非两套独立数据库。
3. `/projects/:id/ai` 管项目 Context 和分析工具；`/projects/:id/practice` 是固定 CSV 实践；`/workflows/:id` 是可编辑工作流。这三种 AI 使用方式不能混讲。
4. 实践中的本人确认、AI 静态建议、教师对教学提交的确认是三种不同证据。当前实践结束不以模型评审通过为必要条件。
5. Spark 是离线固定快照处理，当前运行方式为 `local[2]`，关闭 Spark UI。刷新网页不会重新启动 Spark，不能声称是多节点集群或实时流处理。

### 一次普通请求经过哪里

```text
浏览器页面 views/*.vue
  → 页面专属 composable 或跨页面 Pinia store（按实际页面选择）
  → api/*.ts → api/client.ts（地址、Bearer Token、超时、401）
  → FastAPI main.py → api/v1/router.py → 具体路由
  → api/deps.py（当前用户、Service、Repository、数据库会话的装配）
  → services/*.py（业务规则、授权、流程）
  → repositories/*.py（查询、锁、持久化）
  → models/*.py → MySQL
  ← schemas/*.py 定义的响应 → 前端 types → 页面展示
```

入口书签：[frontend/src/main.ts:13 · const app =](../../frontend/src/main.ts#L13)、[frontend/src/router/index.ts:7 · const router =](../../frontend/src/router/index.ts#L7)、[frontend/src/api/client.ts:7 · export const apiClient](../../frontend/src/api/client.ts#L7)、[backend/app/main.py:11 · create_app](../../backend/app/main.py#L11)、[backend/app/api/v1/router.py:23 · api_router =](../../backend/app/api/v1/router.py#L23)、[backend/app/api/deps.py:73 · get_db_session](../../backend/app/api/deps.py#L73)。

## 2. 目录职责：看到文件夹就知道该去哪里

| 目录 | 责任 | 阅读时关注什么 |
|---|---|---|
| `frontend/src/views` | URL 对应的页面 | 页面按钮、表单、加载动作 |
| `frontend/src/layouts` | 登录后页面外壳 | 菜单、导航、布局 |
| `frontend/src/components` | 表单、图表、画布等组件 | props 输入、emit 输出、实际复用范围 |
| `frontend/src/composables` | 实践、离线分析、工作流运行的组合逻辑 | 状态、请求取消、轮询和卸载清理 |
| `frontend/src/stores` | Pinia 状态及跨页面操作 | 登录状态、列表、加载和错误状态 |
| `frontend/src/api` | 请求适配 | HTTP 方法、路径、入参、超时 |
| `frontend/src/types` | TypeScript 数据契约 | 与后端响应字段是否对应 |
| `frontend/src/domain` | 前端领域规则和映射 | 固定模板、图校验、选项、展示规则 |
| `frontend/src/styles`、`assets` | 样式、图片、字体 | 业务逻辑不在这里 |
| `backend/app/api/v1` | HTTP 接口 | 路径、请求 schema、依赖、服务调用 |
| `backend/app/services` | 业务用例 | 权限、状态变化、幂等、事务编排 |
| `backend/app/repositories` | 数据访问 | where 条件、行锁、提交/回滚 |
| `backend/app/models` | SQLAlchemy 表映射 | 表名、字段、外键、唯一约束 |
| `backend/app/schemas` | Pydantic 请求和响应 | 校验、可选字段、枚举；不是数据库表 |
| `backend/app/core` | 配置、数据库、鉴权、错误、日志 | `.env` 的读取与 JWT |
| `backend/app/ai` | 模型供应商通信 | Provider、HTTP、超时重试 |
| `backend/app/agents` | 项目分析、提示词、报告等 Agent | 输入/输出结构、提示词构建与解析 |
| `backend/app/context` | 项目 Context | 字段来源、版本、读写策略和失效传播 |
| `backend/app/workflow` | 图执行引擎 | 拓扑次序、节点注册、预算和失败处理 |
| `backend/app/practice` | 固定实践模板与 AI 建议 | 题目、声明输出、评审结构 |
| `analytics` | 离线 Spark 作业 | ODS → DWD → ADS、数据质量和指标口径 |
| `backend/scripts` | 导出、发布、迁移、验证入口 | 名称为 verify 的脚本也应先看副作用，不能当只读工具直接运行 |
| `backend/tests` | 自动化测试 | 断言解释边界；测试存在不等于本次全部通过 |
| `backend/schema.sql`、`backend/migrations` | 建表与增量结构 | 与 ORM 一起理解；不要在答辩时临时执行迁移 |
| `scripts`、`一键启动.cmd` | 本机启动 | 服务检查、端口占用、日志 |
| `开发相关文档` | 说明、阶段证据及部分运行所需数据 | **不能整目录随意改名或搬走** |
| `docs/ai-worklogs` | 开发操作与完成报告 | 查变更背景，不替代当前源码 |

目录设计结论：整体按层组织，适合从页面向数据库追踪。复杂度来自业务范围较广、跨模块事务，以及离线流程对阶段资料目录的依赖。答辩前先建立索引比移动目录更有效。

## 3. 功能与核心实现速查

下表的后端路径都是 `backend/app/` 下的实现；完整 HTTP 路径见附录。优先熟悉标有 ★ 的功能。

| 功能/老师可能问的内容 | 前端入口 | 重点业务实现 | 数据落点 |
|---|---|---|---|
| ★ 注册、登录、为什么不能直接进入系统 | `LoginView.vue`、`RegisterView.vue`、`stores/auth.ts` | [backend/app/services/auth.py:51 · login](../../backend/app/services/auth.py#L51)；邀请注册分支在 `services/campus.py` | `users`、校园身份和邀请表 |
| 个人资料、改密码、重置密码 | `ProfileView.vue`、`ResetPasswordView.vue` | `api/v1/users.py`、`services/campus.py` | `users`、`password_resets`、`account_audits` |
| ★ 项目增删改查 | `ProjectsView.vue`、`ProjectDetailView.vue`、`stores/projects.ts` | [backend/app/services/project.py:102 · create_project](../../backend/app/services/project.py#L102)、`update_project` | `projects`、`tags` 及关联表 |
| 首页、工作台任务和记录 | `DashboardView.vue`、`Workspace*View.vue` | [backend/app/services/workspace.py:152 · get_dashboard](../../backend/app/services/workspace.py#L152)、`create_task`、`complete_task` | `daily_tasks`、`learning_records`、`projects` |
| ★ 课程、学习计划、每日任务、学习记录 | `Learning*View.vue`、`stores/learning.ts` | `services/course.py`；[backend/app/services/learning.py:310 · create_plan](../../backend/app/services/learning.py#L310)、`complete_task`、`create_record` | `courses`、`learning_plans`、`daily_tasks`、`learning_records` |
| 校园身份、邀请、管理员账号管理 | `CampusJoinView.vue`、`CampusAdminView.vue` | [backend/app/services/campus.py:344 · redeem_invitation](../../backend/app/services/campus.py#L344)、`update_account` | `campus_memberships`、`campus_invitations`、`account_audits` |
| 教学班、成员、教学任务 | `ClassroomsView.vue`、`ClassroomDetailView.vue`、`TeachingAssignmentDetailView.vue` | [backend/app/services/teaching.py:268 · create_class](../../backend/app/services/teaching.py#L268)、`create_assignment`、`transition_assignment` | `teaching_classes`、`class_memberships`、`teaching_assignments` |
| ★ 学生提交、历史版本、教师反馈、通知 | `SubmissionsView.vue`、`SubmissionDetailView.vue`、`NotificationsView.vue` | [backend/app/services/submission.py:174 · submit](../../backend/app/services/submission.py#L174)、`feedback`、`notifications` | `submissions`、`submission_versions`、`feedback`、`notifications` |
| 社区浏览、评论、点赞、收藏 | `CommunityView.vue`、`CommunityProjectDetailView.vue` | [backend/app/services/community.py:136 · list_projects](../../backend/app/services/community.py#L136)、`create_comment`、`set_like`、`set_favorite` | 社区发布表、`comments`、`likes`、`favorites`、`project_views` |
| 发布申请、审核、举报、申诉 | `CommunityGovernanceView.vue`、项目详情 | [backend/app/services/community.py:180 · request_publication](../../backend/app/services/community.py#L180)、`decide_publication`、`decide_case` | `community_publications`、版本、治理动作与案件表 |
| ★ 项目 Context、项目分析、提示词 | `ProjectAIWorkspaceView.vue`、`ProjectContextCandidates.vue` | [backend/app/services/project_context.py:122 · update_context](../../backend/app/services/project_context.py#L122)；[backend/app/services/agent.py:76 · run_agent](../../backend/app/services/agent.py#L76) | `projects.context_data`、`ai_requests`、`ai_results` |
| ★ 固定 Python/CSV 实践、提交、建议、取消恢复 | `PracticeWorkbenchView.vue`、`usePracticeWorkbench.ts` | [backend/app/services/practice.py:95 · submit_attempt](../../backend/app/services/practice.py#L95)、`action`、`_local_action` | `practice_sessions`、`practice_attempts`、`practice_events`、AI 请求/结果 |
| ★ 工作流编辑、执行、运行历史 | `WorkflowsView.vue`、`WorkflowEditorView.vue`、`WorkflowCanvas.vue` | `services/workflow.py`；[backend/app/workflow/engine.py:116 · run](../../backend/app/workflow/engine.py#L116) | `workflows`、`workflow_nodes`、`workflow_edges`、`workflow_runs`、AI 表 |
| 在线统计与 AI 学习报告 | `AnalyticsView.vue`、`stores/analytics.ts` | [backend/app/services/statistics.py:97 · get_today](../../backend/app/services/statistics.py#L97)；[backend/app/services/learning_report.py:73 · generate](../../backend/app/services/learning_report.py#L73) | 在线业务数据、`learning_reports`、AI 表 |
| ★ Spark 离线分析、图表 | `OfflineAnalyticsView.vue`、`useOfflineAnalytics.ts`、`EChartPanel.vue` | [analytics/spark_job.py:107 · run_job](../../analytics/spark_job.py#L107)；[backend/app/services/analytics.py:103 · get_batch](../../backend/app/services/analytics.py#L103) | 离线 Parquet/JSON、`analytics_batches`、`analytics_daily_metrics` |
| ★ 分析建议转学习任务 | `OfflineAnalyticsView.vue`、`api/offlineAnalytics.ts` | [backend/app/services/practice_recommendations.py:11 · build_recommendations](../../backend/app/services/practice_recommendations.py#L11)；[backend/app/services/learning.py:193 · create_task_from_recommendation](../../backend/app/services/learning.py#L193) | `daily_tasks`、`practice_recommendation_applications` |

## 4. 九条重点调用链：老师追问时按这个顺序打开

### 4.1 登录和权限

`LoginView → stores/auth.login → api/auth → POST /auth/login → AuthService.login → UserRepository + SecurityService → JWT → sessionStorage → apiClient Authorization`。

- 登录路由还消费一次性滑块凭证并执行限流：[backend/app/api/v1/auth.py:89 · login](../../backend/app/api/v1/auth.py#L89)。不要只介绍密码校验而漏掉入口条件。
- [backend/app/services/auth.py:51 · login](../../backend/app/services/auth.py#L51)：检查用户名/邮箱、密码哈希和账号启用状态。
- [backend/app/core/security.py:32 · class SecurityService](../../backend/app/core/security.py#L32)：密码哈希与 JWT；[frontend/src/auth/session.ts:7 · export function getAccessToken](../../frontend/src/auth/session.ts#L7)：Token 存储。
- [backend/app/api/deps.py:129 · get_current_user](../../backend/app/api/deps.py#L129)：服务端恢复用户身份；资源归属还要在具体 Service 中检查。
- [frontend/src/router/index.ts:184 · router.beforeEach](../../frontend/src/router/index.ts#L184)：前端路由守卫只控制界面导航，服务端授权不能省略。

答辩表达：密码以哈希保存，成功登录获得 Token，后续请求携带 Token；后端同时校验账号状态、会话版本和具体资源权限。

### 4.2 学习计划、任务和记录

`LearningOverview/Tasks/Records → stores/learning → api/learning → /courses 或 /learning → CourseService/LearningService → Repository → MySQL`。

重点看 [backend/app/services/learning.py:193 · create_task](../../backend/app/services/learning.py#L193)、[backend/app/services/learning.py:459 · complete_task](../../backend/app/services/learning.py#L459)、[backend/app/services/learning.py:495 · create_record](../../backend/app/services/learning.py#L495)。任务是“准备做什么”，记录是“发生了什么”，不能用任务完成自动推断投入时长或知识掌握。

工作台另有 [backend/app/services/workspace.py:236 · complete_task](../../backend/app/services/workspace.py#L236)，也处理 `DailyTask`。比较两条入口时同时看关联计划和取消状态的限制。`WorkspaceRepository` 与 `LearningRepository` 名字不同，不代表有两套 `daily_tasks` 表。

### 4.3 教学提交和教师确认

`教学任务/提交详情 → api/submissions → SubmissionService.submit → submission_versions`；随后 `教师反馈 → SubmissionService.feedback → Feedback + 状态更新 + 必要学习记录 + Notification`。

[backend/app/services/submission.py:393 · feedback](../../backend/app/services/submission.py#L393) 是重点：在事务中检查教师成员资格、最新提交版本、教学任务状态、revision 和是否已有反馈。`accept` 分支产生教师确认来源的学习记录，其时长为 `None`，不能补成虚构学习分钟数。

Spark 的 [analytics/learning_process.sql:1 · -- @view trusted_records](../../analytics/learning_process.sql#L1) 会通过反馈、版本、班级成员及学习记录的关联验证教学来源，不能仅凭记录 metadata 自称“教师确认”就计入可信来源。

### 4.4 项目 Context 和通用 Agent

`ProjectAIWorkspaceView → api/workflowContext → ProjectContextService → ProjectContext/ContextManager → projects.context_data`。

Context 是结构化项目资料，包含版本和字段来源，用于给 Agent 提供受控上下文。核心文件：[backend/app/context/project_context.py:22 · class ProjectContext](../../backend/app/context/project_context.py#L22)、[backend/app/context/context_manager.py:106 · merge](../../backend/app/context/context_manager.py#L106)、[backend/app/services/project_context.py:122 · update_context](../../backend/app/services/project_context.py#L122)。

分析调用为 `api/agents → AgentService.run_agent → 对应 Agent → BaseAgent.run → AIClient.complete → DeepSeekProvider`。[backend/app/agents/base.py:75 · run](../../backend/app/agents/base.py#L75) 负责输入验证和输出解析；[backend/app/ai/client.py:53 · complete](../../backend/app/ai/client.py#L53) 处理有界通信；[backend/app/ai/deepseek.py:81 · class DeepSeekProvider](../../backend/app/ai/deepseek.py#L81) 是供应商适配。

不要把 `Agent`、`Provider`、`Context` 当成同一个东西：分别负责业务任务、外部模型通信、输入资料与状态。

### 4.5 固定实践状态机

`PracticeWorkbenchView → usePracticeWorkbench → api/practice → /practice-sessions → PracticeService → PracticeRepository + PracticeGuidance/Review Agent`。

当前模板固定为 `python-learning-csv / 1.0`，有理解和实现两个步骤。阅读 [backend/app/practice/templates.py:97 · get_template](../../backend/app/practice/templates.py#L97)、[backend/app/services/practice.py:43 · create](../../backend/app/services/practice.py#L43)。

| 操作 | 关键实现 | 必须讲清的条件 |
|---|---|---|
| 创建 | `create` | 校验项目归属、Context 版本和模板，保存快照 |
| 阅读后直接开始 | `_local_action(confirm)` | understand/ready 可直接确认进入 implement，无需调用模型 |
| 提交代码 | `submit_attempt` | `request_key` 防重复，`expected_revision` 防覆盖，创建新的 attempt |
| 获取提示/评审 | `action` | 先短事务预约，再在事务外调用模型，最后按 operation 身份写回 |
| 取消/恢复 | `_local_action` | 改变状态和 revision；迟到响应不能覆盖已变更状态 |
| 用户结束 | `_can_complete`、`_local_action` | 绑定当前代码版本，由本人明确确认；不要求 AI 判定通过 |
| 接收返回 | `_finish` | 对比当前 revision、operation、request、attempt 等身份 |

关键书签：[backend/app/services/practice.py:158 · action](../../backend/app/services/practice.py#L158)、[backend/app/services/practice.py:331 · _local_action](../../backend/app/services/practice.py#L331)、[backend/app/services/practice.py:397 · _can_complete](../../backend/app/services/practice.py#L397)、[backend/app/services/practice.py:416 · _finish](../../backend/app/services/practice.py#L416)。

`declared_output` 是用户声明的输出，`practice/evidence.py` 对它进行比较；它不是在服务器执行学生代码得到的结果。AI 静态评审是辅助线索。实践状态 `completed` 表示本人完成该会话的审阅流程，不能解释为老师批准、代码实际运行通过或能力达标。

### 4.6 可编辑工作流

`WorkflowEditorView/WorkflowCanvas → stores/workflows + api/workflows → WorkflowService → WorkflowEngine.run → 注册的节点 Agent → complete_node`。

- 编辑图：[backend/app/services/workflow.py:380 · replace_graph](../../backend/app/services/workflow.py#L380)；前端图相关规则在 `frontend/src/domain/workflow.ts`。
- 执行：[backend/app/workflow/engine.py:473 · _build_plan](../../backend/app/workflow/engine.py#L473) 确定执行顺序和范围；`run` 检查版本、前置节点、总超时和 Token 预算，顺序调用节点。
- 注册与装配：`backend/app/workflow/registry.py`、`backend/app/api/deps.py`，不能仅看 Agent 类是否存在就断言它可以被实际调用。
- 状态持久化：[backend/app/repositories/workflow_execution.py:191 · complete_node](../../backend/app/repositories/workflow_execution.py#L191)。
- UI 跟踪：[frontend/src/composables/useWorkflowExecution.ts:23 · function refresh](../../frontend/src/composables/useWorkflowExecution.ts#L23) 轮询运行记录，不是 WebSocket 推送。

**2026-11-10 更新：** 新规划运行在临时 Context 中串联候选，`complete_node` 只保存结果；`ProjectContextService.adopt_planning` 校验来源和版本后更新正式资料。无 candidate-v1 标记的旧运行保持历史自动写回解释，旧记录不支持新采纳动作。固定实践仍只保存提交和建议。

### 4.7 Spark 从快照到图表

```text
backend/scripts/export_ods_snapshot.py：MySQL 一致性只读快照
 → 固定 ODS 文件 + manifest
 → analytics/spark_quality.py：规范化、去重和关系校验
 → analytics/learning_process.sql：学习记录/任务/教学提交事实与汇总
 → analytics/practice_process.sql：实践事实与汇总（启用 2.0 时）
 → analytics/spark_job.py：DWD/ADS Parquet、answers、quality、lineage
 → analytics/prepare_publication.py：受控验收产物转发布输入
 → backend/scripts/publish_analytics.py → AnalyticsService.publish
 → analytics_batches + analytics_daily_metrics
 → GET /offline-analytics/batches/{batch_id}
 → useOfflineAnalytics → OfflineAnalyticsView → EChartPanel
```

ODS 是原始快照；DWD 是校验、清洗、关联后的事实；ADS 是面向页面指标的汇总。这些名称对应真实输出目录，不只是论文术语。

阅读顺序：[backend/scripts/export_ods_snapshot.py:254 · export_snapshot](../../backend/scripts/export_ods_snapshot.py#L254) → [analytics/spark_quality.py:30 · normalize](../../analytics/spark_quality.py#L30) → [analytics/learning_process.sql:12 · -- @view record_facts](../../analytics/learning_process.sql#L12) → [analytics/spark_job.py:107 · run_job](../../analytics/spark_job.py#L107) → [backend/app/services/analytics.py:69 · publish](../../backend/app/services/analytics.py#L69) → [frontend/src/composables/useOfflineAnalytics.ts:303 · export function buildOfflineChartData](../../frontend/src/composables/useOfflineAnalytics.ts#L303)。

发布前会验证质量报告、比例分子分母、日汇总与专题总数等；读取端只显示属于当前用户的 `completed` 批次，见 [backend/app/repositories/analytics.py:44 · get_visible](../../backend/app/repositories/analytics.py#L44)。完成批次禁止被不同内容覆盖。

**当前可达限制：** 导出 CLI 的 `main` 仍限定隔离库 `scholarhub_l4_s02_20261020` 和主体 3/4；发布准备脚本要求作业在阶段受控清单中。因此“每个新注册用户都能从页面一键分析自己的最新数据”不符合现有入口。函数支持接收参数，不能等同于产品已有开放入口。

### 4.8 离线建议转任务

`读取批次 → build_recommendations → 前端填写并提交 → create_task_from_recommendation → task + application 同一事务保存`。

[backend/app/services/practice_recommendations.py:11 · build_recommendations](../../backend/app/services/practice_recommendations.py#L11) 按同会话、验收项、问题类别归组，要求至少两次不同提交的重复线索，并核对最新提交来源；这是一条确定性提醒规则，不是预测模型。

[backend/app/services/learning.py:193 · create_task_from_recommendation](../../backend/app/services/learning.py#L193) 重新验证批次、候选版本、会话和事件来源，防止把过时建议直接写成任务。`request_key` 支持同请求重放；候选唯一约束防止重复生成任务。用户可编辑标题、日期和关联项目，不是自动排程。

### 4.9 社区作品与治理

`项目详情申请发布 → CommunityService.request_publication → 审核决定 → 社区可见作品`；评论、点赞、收藏走各自操作；举报和申诉走治理案件。

重点看 [backend/app/services/community.py:180 · request_publication](../../backend/app/services/community.py#L180)、[backend/app/services/community.py:392 · decide_publication](../../backend/app/services/community.py#L392)、[backend/app/services/community.py:683 · decide_case](../../backend/app/services/community.py#L683)。旧 `/projects/{id}/publish` 仍有兼容路由，但其 POST 调用 `reject_legacy_publish`，不能把“存在路由”解释为直接发布仍受支持。

## 5. 指标口径：图表每个数从哪里来

| 指标 | 核心 SQL/函数 | 答辩解释 |
|---|---|---|
| 记录数、已知分钟、活跃天数 | `learning_process.sql / ads_records` | 记录数量、已知时长求和、不同日期数；不等于掌握程度 |
| 未知时长与 0 分钟 | `ads_records` | `NULL` 表示未知，0 是已知零，不能混为同一种缺失 |
| 任务完成率 | `ads_tasks` | completed / total，取消任务在总数口径中；零分母显示无样本 |
| 逾期未完成 | `task_facts` | 计划日期早于截点本地日期，状态仍 pending/in_progress |
| 修订率、确认率 | `cohort_facts / ads_topic` | 按首次提交进入窗口的提交群组统计，不是任意版本简单计数 |
| 首次反馈等待 | `cohort_facts / ads_topic` | 首次反馈与它所对应提交版本的时间差，另统计覆盖数和区间 |
| 日趋势 | `ads_daily` | 学习记录、任务、提交群组按日期汇总后合并 |
| 实践事件、重复建议来源 | `practice_process.sql`、`practice_ads.py` | 基于固定快照与事件绑定；模型线索不能作为真实错误标签 |
| 任务建议 | `build_recommendations` | 确定性规则生成可选自测任务候选 |

统计窗口以 `Asia/Shanghai` 业务日期解释，时间戳转 UTC 过滤；任务的 DATE 不能当成 UTC 时间戳平移。快照截点以后发生的事件不应被当作当时已经发生。

## 6. 可读性检查结果与目录改进建议

总体判断：基础分层可读，身份和状态约束较明确；复杂场景需要跨文件阅读。主要问题是职责集中、命名容易混淆、个别模块代码压缩，以及实验资料与运行契约耦合。以下是源码检查意见，不是已实施的重构。

| 优先级 | 发现与证据 | 对理解/维护的影响 | 建议 |
|---|---|---|---|
| 高 | `export_ods_snapshot.py` 在模块加载时读取阶段样例 schema；`spark_job.py` 读取阶段数据字典；`prepare_publication.py` 读取阶段清单 | 文档移动可能直接使导出、分析或发布失败；目录名称隐藏真实运行依赖 | 将稳定契约与阶段证据区分管理；迁移前逐条核对引用并回归。当前保留原位置 |
| 高 | `WorkflowEngine.run` 从第 116 行起，处理执行、预算、Agent 调用、Context 合并、持久化和多类异常 | 追踪一个节点成功/失败的状态变化需阅读很长控制流 | 后续可按执行计划、单节点执行、终结处理拆分，保持事务和版本检查边界 |
| 高 | `PracticeService.action` 同时处理动作路由、重放、状态门槛、输入准备、请求预约和模型调用 | 动作 × 状态 × 提交版本的组合不易掌握 | 先保留本指南状态入口表；再考虑按本地动作、模型操作准备、结果提交分离 |
| 中 | `services/community.py` 共 1177 行，含作品查询、发布审核、互动、举报及申诉 | 不同业务变化集中在一个类中 | 可按 publication、interaction、governance 用例分组；不是机械按行数拆文件 |
| 中 | `ProjectAIWorkspaceView.vue` 共 641 行，包含 Context 表单、JSON 映射、Agent 操作、请求恢复和导航清理 | UI 与业务状态变化耦合，读模板前要理解大量脚本 | 后续按 Context 编辑与 Agent 运行两个稳定职责提取 composable |
| 中 | `services/analytics.py` 使用 `r/t/c/p` 等缩写和很长的复合校验；`repositories/analytics.py` 多处缺少参数/返回标注 | 难以快速区分记录、任务、教学群组及发布契约 | 使用领域全名；把各指标一致性检查按主题命名；补边界类型 |
| 中 | `services/practice.py` 直接导入并抛出 FastAPI `HTTPException`，同时使用领域异常 | Service 与传输层耦合，CLI/测试重用时需了解 HTTP 语义 | 后续统一领域错误，再由 API 映射状态码；先保留现有兼容行为 |
| 中 | `workspace/learning`、在线 `analytics/offline-analytics`、`agent/workflow/practice` 名字相近但语义不同 | 仅根据文件名很容易找错功能或夸大实现范围 | 按本指南功能表定位，维护模块说明；不急于重命名公共 API |
| 中 | `styles/main.css` 共 1619 行，另有页面级样式文件 | 定位外观规则需要理解全局与局部覆盖关系 | 按基础令牌、通用布局、业务样式审视归属；已有专属样式可作为分组依据 |

值得保留的做法：

- `api/client.ts` 集中请求基础设置；业务 API 和 types 分开。
- 后端普遍具有路由、Service、Repository、Schema、Model 边界，依赖装配可集中查阅。
- `useWorkflowExecution` 有请求序号、卸载检查和轮询清理，避免旧响应覆盖。
- 实践服务对短事务、事务外模型调用、迟到结果隔离有解释约束的注释。
- 离线批次与建议任务有来源、版本和幂等检查，便于答辩说明数据是如何追溯的。

## 7. 端口、地址、配置与排查

### 7.1 哪个端口干什么

| 服务 | 本项目默认/启动约定 | 配置依据 | 本次只读检查 |
|---|---|---|---|
| Vite 前端 | `127.0.0.1:5173` | `scripts/Start-ScholarHub.ps1` 显式 `--port 5173 --strictPort` | 未检测到 5173 监听；登录页不可达 |
| FastAPI 后端 | `127.0.0.1:8000` | 同脚本 `uvicorn app.main:app --host 127.0.0.1 --port 8000` | 未检测到 8000 监听；health/docs 不可达 |
| MySQL | 通常 `3306`，应用实际目标取 `DATABASE_URL` | `backend/app/core/config.py`、`core/database.py` | 检测到 `:::3306` 监听；不据此宣称应用账号、目标库连接成功 |
| Spark | 当前无固定网页服务端口 | `analytics/spark_job.py / make_session` | 本地执行 `local[2]` 且 `spark.ui.enabled=false`；4040 不是当前必须启动的页面 |
| DeepSeek | 后端对外 HTTPS 请求（通常 443） | `AISettings.deepseek_base_url` | 不属于需要在本机开启的模型端口；本次未发模型请求 |

本次监听检查还包含 4040、8080、7077，均未检测到监听。结果只代表检查时刻；端口监听不是完整业务验收。

### 7.2 必须认得的地址

- 网页登录：[http://127.0.0.1:5173/login](http://127.0.0.1:5173/login)
- 后端健康检查：[http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health)
- Swagger 接口文档：[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- OpenAPI JSON：[http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

`5173` 提供网页资源，`8000` 提供业务 API，`3306` 提供数据库协议。浏览器不直接连接 MySQL，`/docs` 也不在前端端口。

### 7.3 前端到底把请求发到哪里

[frontend/src/api/client.ts:5 · const fallbackBaseUrl](../../frontend/src/api/client.ts#L5) 使用 `VITE_API_BASE_URL`，未设置时回退到 `http://127.0.0.1:8000/api/v1`。当前 `vite.config.ts` 只有 Vue 插件和路径别名，没有配置 API 代理。

后端 [backend/app/core/config.py:31 · cors_origins_raw:](../../backend/app/core/config.py#L31) 默认允许 `http://localhost:5173`、`http://127.0.0.1:5173`；实际可被 `.env` 的 `CORS_ORIGINS` 覆盖。`localhost` 和 `127.0.0.1` 是不同来源字符串，换端口也会改变来源。

| 要修改的内容 | 必须一起核对 |
|---|---|
| 前端 5173 改为其他端口 | Vite 启动参数、后端 CORS、浏览器入口；一键脚本还写死了就绪地址、端口检查和互斥标识 |
| 后端 8000 改为其他端口 | Uvicorn 端口、前端 `VITE_API_BASE_URL`、后端健康检查地址及一键脚本中的端口引用 |
| API 前缀 `/api/v1` 改变 | 后端 `API_V1_PREFIX` 与前端 API base URL；`/docs` 默认仍是根路径 |
| 访问另一台电脑上的服务 | `127.0.0.1` 指浏览器所在电脑；需共同规划监听地址、后端目标地址、CORS 与网络访问规则 |
| 数据库端口改变 | `DATABASE_URL`；快照导出 CLI 另外明确限制为本机 3306，不能只改连接串就认为离线入口可用 |

前端环境配置变更后应重启 Vite；生产构建中的 `VITE_` 值是在构建阶段注入。后端配置使用缓存，改 `.env` 后应重启后端。不要在文档或截图展示密码、JWT 密钥、模型 API Key。

### 7.4 启动与最短排查顺序

已有环境准备好时，项目根目录双击 `一键启动.cmd`，或运行：

```powershell
# 在项目根目录执行。启动服务会改变运行状态；以下是操作说明，本次未执行。
.\scripts\Start-ScholarHub.ps1 -NoBrowser
# 只准备网页服务，可跳过 WSL/PySpark 环境检查：
.\scripts\Start-ScholarHub.ps1 -SkipWsl -NoBrowser
```

一键脚本会检查/启动 MySQL、核对后端配置与必需表、启动前后端；默认模式还检查 WSL/PySpark/Java。它不会替用户执行整条 Spark 作业及发布，也不会自动迁移数据库。端口被无法确认归属的进程占用时停止并提示，不主动杀进程。日志位于 `%LOCALAPPDATA%\ScholarHub\startup`。

只读排查命令（PowerShell）：

```powershell
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
  Where-Object { $_.LocalPort -in 5173,8000,3306 } |
  Select-Object LocalAddress,LocalPort,OwningProcess
Invoke-WebRequest http://127.0.0.1:8000/api/v1/health -UseBasicParsing
Invoke-WebRequest http://127.0.0.1:5173/login -UseBasicParsing
# 得到 PID 后查看进程名，不需要先结束进程：
Get-Process -Id <替换为查到的PID>
```

| 现象 | 先查什么 |
|---|---|
| 浏览器连接被拒绝 | 对应端口是否监听，启动日志是否报配置/依赖问题 |
| 网页能开，所有接口失败 | 开发者工具 Network 的实际请求 URL、8000 服务、CORS |
| 后端 health 成功但登录失败 | 数据库连接、账户状态、滑块凭证、错误码；health 不能证明所有业务正常 |
| 返回 401 | Token 缺失、过期或会话版本撤销 |
| 返回 403 | 身份存在但无该资源/角色操作权限 |
| 返回 409 | 版本、当前状态或幂等键冲突；先刷新当前数据 |
| 返回 422 | 请求字段、类型或业务输入不符合约束，检查响应详情 |
| 页面开到 5174 等地址 | 普通 `npm run dev` 没写 `--strictPort`；实际端口看终端，一键启动则固定 5173 并拒绝漂移 |
| AI 请求很慢 | 分清网络超时和后端是否已受理；普通 Axios 超时 5 秒，实践动作单独设置 180 秒，学习报告 190 秒 |
| 离线页面无批次 | 当前用户是否有 completed 批次、筛选类型与日期是否匹配；不是刷新就会生成 |

## 8. 答辩高频追问及简答

| 问题 | 建议回答的核心内容 | 打开哪里 |
|---|---|---|
| 你项目的主线是什么？ | 学习行为采集、固定快照分析、可视化和可追溯任务建议 | 第 1、4.7、4.8 节 |
| 前后端如何通信？ | Axios 发 HTTP/JSON，Bearer Token 认证，FastAPI 路由调用 Service | `api/client.ts`、`api/v1/router.py` |
| 为什么分 Controller/Service/Repository？ | 分离协议、业务规则和数据库查询，便于定位与测试 | `api/v1/projects.py`、`services/project.py`、`repositories/project.py` |
| 页面功能对应哪个文件？ | 根据前端路由找 View，再跟 API/Store 导入 | 附录 A |
| 数据存在哪里？ | 日常业务存 MySQL；Spark 中间结果为文件；发布结果再存 MySQL | 附录 C、第 4.7 节 |
| Spark 用于哪一段？ | 固定快照清洗、关联、聚合和产物生成；网页读取发布结果 | `spark_job.py`、两份 SQL |
| 是否实时大数据系统？ | 当前是本地双线程离线批处理；没有实时流或多节点运行证据 | `make_session` |
| 数据脏了怎么处理？ | 先做规范化、重复与关系检查，失败产物不作为完成批次发布 | `spark_quality.py`、`validate_payload` |
| 为什么图表看不到刚增加的记录？ | 固定快照有截点，需要新的导出、计算、发布；目前入口仍受控 | 第 4.7 节 |
| AI 是否自动给学生评分？ | 提供静态辅助建议；实践本人确认与教师反馈分开，不能推出成绩 | `_can_complete`、`SubmissionService.feedback` |
| 怎么避免重复提交？ | 请求键重放、版本校验、事务及唯一约束各解决不同问题 | `submit_attempt`、`create_task_from_recommendation` |
| 什么是 Context？ | 带版本和来源的结构化项目资料，不是任意聊天记录 | `project_context.py`、`context_manager.py` |
| 工作流如何执行？ | 校验图和版本，按依赖次序有界执行节点，保存状态和结果 | `WorkflowEngine._build_plan/run` |
| 建议为什么可信？ | 来源可追溯、规则可解释，但仍是模型线索；用户自己决定采用 | `build_recommendations` |
| 你的代码还有什么可改进？ | 复杂 Service/页面职责较集中，资料目录承载运行契约，命名容易混淆 | 第 6 节具体证据 |
| 换一个端口为什么登录不了？ | 前端地址、API 地址、后端监听和 CORS 必须匹配 | 第 7 节 |

不要背“我实现了所有功能、性能提升多少”等无法仅凭源码证明的个人或效果结论。展示具体调用链和边界，比堆框架名更有说服力。

## 9. 建议阅读顺序与自测

1. **入口与分层（约 30 分钟）**：`main.ts → router → api/client → main.py → api/v1/router → deps`。能画出请求往返路径。
2. **普通业务（约 60 分钟）**：项目创建、任务完成、学习记录创建各跟一条链。能解释 Schema 和 Model 的区别。
3. **教学证据（约 45 分钟）**：提交版本和反馈事务。能区别教师确认记录与普通记录。
4. **AI 与实践（约 90 分钟）**：Context、Agent、实践状态机。能解释 `revision/request_key/operation_id/attempt_id` 各自用途。
5. **Spark 主线（约 90 分钟）**：快照、质量、SQL、发布、图表。能解释一个指标的分子分母、截点和数据来源。
6. **工作流与社区（约 60 分钟）**：图执行、Context 写回、发布审核。能区分页面按钮和服务端权限。
7. **现场定位（约 20 分钟）**：使用附录随机抽 5 个页面、5 个接口；一分钟内找到 Service 和数据表。

这些时间是学习安排建议，并非测量结果。若某文件或原理看不懂，请继续追问 AI，指定文件和函数即可；本文用于功能定位和重点流程理解，不替代所有文件的逐行讲解。

可配合阅读的现有测试：`backend/tests/test_auth.py`、`test_learning.py`、`test_submissions.py`、`test_practice_service.py`、`test_practice_submission.py`、`test_workflow_engine.py`、`test_analytics.py`、`test_practice_analytics.py`、`test_s10_pipeline.py`。先看测试输入和断言，再反查实现；涉及 MySQL 验证脚本或真实模型的入口不要直接当作无副作用演示。

## 10. 关键代码摘录

以下摘录直接来自本次工作区，保留原文；每段附上用途和源码位置，适合答辩时快速展开。

### 请求基础地址

来源：[frontend/src/api/client.ts:5](../../frontend/src/api/client.ts#L5)

```typescript
const fallbackBaseUrl = 'http://127.0.0.1:8000/api/v1'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || fallbackBaseUrl,
  timeout: 5000,
  headers: {
    Accept: 'application/json',
  },
})
```

前端直接请求后端地址；baseURL 包含 API 前缀，业务封装只追加端点路径。

### 登录凭证校验

来源：[backend/app/services/auth.py:51](../../backend/app/services/auth.py#L51)

```python
    def login(self, *, identifier: str, password: str) -> AccessToken:
        user = self._repository.get_by_identifier(identifier)
        if user is None:
            self._security.perform_dummy_password_check(password)
            raise AuthenticationRequiredError("用户名/邮箱或密码错误")
        if not self._security.verify_password(password, user.password_hash):
            raise AuthenticationRequiredError("用户名/邮箱或密码错误")
        if not user.is_active:
            raise PermissionDeniedError("账号当前不可用")
        return self._security.create_access_token(user.id, user.auth_version or 0)
```

密码校验、账号状态是后端规则；登录入口另外还有滑块与限流。

### 实践结束条件

来源：[backend/app/services/practice.py:397](../../backend/app/services/practice.py#L397)

```python
    def _can_complete(attempt: PracticeAttempt, item: PracticeSession) -> bool:
        # 本人只确认已审阅当前提交；模型建议、声明值与自测声明均不裁决结束。
        binding = (attempt.feedback or {}).get("binding", {})
        submitted_revision = binding.get("submitted_revision")
        return (bool(attempt.code_text.strip()) and len(attempt.code_text) <= 12000
            and attempt.status in ("submitted", "reviewed", "review_failed")
            and item.current_step_key == attempt.step_key == "implement"
            and attempt.session_id == item.id
            and binding.get("attempt_id") == attempt.id and binding.get("attempt_no") == attempt.attempt_no
            and binding.get("template_version") == item.template_version
            and binding.get("context_version") == item.context_version
            and type(submitted_revision) is int and 1 <= submitted_revision < item.revision)

```

这里校验当前提交的绑定和状态，没有把模型结论作为结束条件。实际结束还需本地动作分支校验当前尝试并记录本人确认。

### Spark 运行模式

来源：[analytics/spark_job.py:45](../../analytics/spark_job.py#L45)

```python
def make_session():
    return (SparkSession.builder.appName("ScholarHub-S04").master("local[2]")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "8")
            .config("spark.ui.enabled", "false")
```

local[2] 使用本机两个工作线程；UI 被禁用，不能把 4040 不可达当成作业异常。

### 任务指标口径

来源：[analytics/learning_process.sql:71](../../analytics/learning_process.sql#L71)

```sql
-- @view ads_tasks
WITH a AS (
 SELECT sc.owner_user_id,count(t.id) total,
 sum(CASE WHEN status='completed' THEN 1 ELSE 0 END) completed,
 sum(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) cancelled,coalesce(sum(overdue_unfinished),0) overdue_unfinished
 FROM scope sc LEFT JOIN task_facts t ON t.user_id=sc.owner_user_id GROUP BY sc.owner_user_id
)
SELECT *, cast(cast(completed AS DECIMAL(30,10))*100/nullif(total,0) AS DECIMAL(30,6)) percent,
 CASE WHEN total>0 AND completed=total THEN true ELSE false END eligible_to_complete_plan FROM a
```

completed 为分子、total 为分母；nullif 避免零分母，取消数另列。

### 只读取本人完成批次

来源：[backend/app/repositories/analytics.py:44](../../backend/app/repositories/analytics.py#L44)

```python
    def get_visible(self, batch_id, owner):
        return self.session.scalar(select(AnalyticsBatch).where(
            AnalyticsBatch.batch_id == batch_id, AnalyticsBatch.owner_user_id == owner,
            AnalyticsBatch.state == "completed").execution_options(populate_existing=True))
```

用户归属和 completed 条件在服务端查询中落实，前端隐藏按钮不能代替此检查。

### 导出命令的当前范围

来源：[backend/scripts/export_ods_snapshot.py:335](../../backend/scripts/export_ods_snapshot.py#L335)

```python
    # 本轮入口限定已核实目标；扩展到业务源时必须明确数据授权及 kind。
    if args.database != "scholarhub_l4_s02_20261020" or args.owner not in (3, 4):
        parser.error("本轮只支持已授权隔离源与虚构主体3/4")
    url = make_url(Settings().database_url)
    if url.host not in ("localhost", "127.0.0.1") or (url.port or 3306) != 3306:
        parser.error("连接目标与授权不一致")
    engine = create_engine(url.set(database=args.database), echo=False)
```

CLI 目前限定隔离源与虚构主体；这是实际入口限制，不可讲成任意账号都能自动抽取。


## 附录 A：全部注册页面与前端直接依赖

由当前 `frontend/src/router/index.ts` 提取。依赖列只列 View 直接导入的 api/store/composable，不代表所有间接调用；嵌套组件可能再发请求。`AppLayout` 是登录后外壳，未知路由重定向到 `/`。

| URL | 页面位置 | 直接导入的数据/状态模块 |
|---|---|---|
| /login | [views/LoginView.vue](../../frontend/src/views/LoginView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /register | [views/RegisterView.vue](../../frontend/src/views/RegisterView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /reset-password | [views/ResetPasswordView.vue](../../frontend/src/views/ResetPasswordView.vue#L1) | [api/auth](../../frontend/src/api/auth.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1) |
| / | [layouts/AppLayout.vue](../../frontend/src/layouts/AppLayout.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| / | [views/DashboardView.vue](../../frontend/src/views/DashboardView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1) |
| /community | [views/CommunityView.vue](../../frontend/src/views/CommunityView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/community](../../frontend/src/stores/community.ts#L1) |
| /community/projects/:id | [views/CommunityProjectDetailView.vue](../../frontend/src/views/CommunityProjectDetailView.vue#L1) | [api/community](../../frontend/src/api/community.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1)、[stores/community](../../frontend/src/stores/community.ts#L1) |
| /community/governance | [views/CommunityGovernanceView.vue](../../frontend/src/views/CommunityGovernanceView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/community](../../frontend/src/api/community.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /projects | [views/ProjectsView.vue](../../frontend/src/views/ProjectsView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1) |
| /projects/:id/ai | [views/ProjectAIWorkspaceView.vue](../../frontend/src/views/ProjectAIWorkspaceView.vue#L1) | [api/agents](../../frontend/src/api/agents.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[api/projects](../../frontend/src/api/projects.ts#L1)、[api/workflowContext](../../frontend/src/api/workflowContext.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /projects/:id/practice | [views/PracticeWorkbenchView.vue](../../frontend/src/views/PracticeWorkbenchView.vue#L1) | [composables/usePracticeWorkbench](../../frontend/src/composables/usePracticeWorkbench.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /projects/:id | [views/ProjectDetailView.vue](../../frontend/src/views/ProjectDetailView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/community](../../frontend/src/api/community.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1) |
| /workspace/dashboard | [views/WorkspaceDashboardView.vue](../../frontend/src/views/WorkspaceDashboardView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/workspace](../../frontend/src/stores/workspace.ts#L1) |
| /workspace/tasks | [views/WorkspaceTasksView.vue](../../frontend/src/views/WorkspaceTasksView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1)、[stores/workspace](../../frontend/src/stores/workspace.ts#L1) |
| /workspace/projects | [views/WorkspaceProjectsView.vue](../../frontend/src/views/WorkspaceProjectsView.vue#L1) | [stores/workspace](../../frontend/src/stores/workspace.ts#L1) |
| /workspace/projects/:id | [views/WorkspaceProjectDetailView.vue](../../frontend/src/views/WorkspaceProjectDetailView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/workspace](../../frontend/src/stores/workspace.ts#L1) |
| /workspace/records | [views/WorkspaceRecordsView.vue](../../frontend/src/views/WorkspaceRecordsView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1)、[stores/workspace](../../frontend/src/stores/workspace.ts#L1) |
| /learning | [views/LearningOverviewView.vue](../../frontend/src/views/LearningOverviewView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/learning](../../frontend/src/stores/learning.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1) |
| /learning/tasks | [views/LearningTasksView.vue](../../frontend/src/views/LearningTasksView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[api/learning](../../frontend/src/api/learning.ts#L1)、[api/projects](../../frontend/src/api/projects.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1)、[stores/learning](../../frontend/src/stores/learning.ts#L1) |
| /learning/records | [views/LearningRecordsView.vue](../../frontend/src/views/LearningRecordsView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[api/learning](../../frontend/src/api/learning.ts#L1)、[api/projects](../../frontend/src/api/projects.ts#L1)、[stores/learning](../../frontend/src/stores/learning.ts#L1) |
| /workflows | [views/WorkflowsView.vue](../../frontend/src/views/WorkflowsView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[stores/projects](../../frontend/src/stores/projects.ts#L1)、[stores/workflows](../../frontend/src/stores/workflows.ts#L1) |
| /workflows/:id | [views/WorkflowEditorView.vue](../../frontend/src/views/WorkflowEditorView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[api/workflowContext](../../frontend/src/api/workflowContext.ts#L1)、[composables/useWorkflowExecution](../../frontend/src/composables/useWorkflowExecution.ts#L1)、[stores/workflows](../../frontend/src/stores/workflows.ts#L1) |
| /offline-analytics | [views/OfflineAnalyticsView.vue](../../frontend/src/views/OfflineAnalyticsView.vue#L1) | [composables/useOfflineAnalytics](../../frontend/src/composables/useOfflineAnalytics.ts#L1) |
| /analytics | [views/AnalyticsView.vue](../../frontend/src/views/AnalyticsView.vue#L1) | [stores/analytics](../../frontend/src/stores/analytics.ts#L1) |
| /profile | [views/ProfileView.vue](../../frontend/src/views/ProfileView.vue#L1) | [api/auth](../../frontend/src/api/auth.ts#L1)、[api/campus](../../frontend/src/api/campus.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /campus/join | [views/CampusJoinView.vue](../../frontend/src/views/CampusJoinView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[stores/auth](../../frontend/src/stores/auth.ts#L1) |
| /campus/classes | [views/ClassroomsView.vue](../../frontend/src/views/ClassroomsView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[api/teaching](../../frontend/src/api/teaching.ts#L1) |
| /campus/classes/:classId | [views/ClassroomDetailView.vue](../../frontend/src/views/ClassroomDetailView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[api/projects](../../frontend/src/api/projects.ts#L1)、[api/teaching](../../frontend/src/api/teaching.ts#L1) |
| /campus/assignments/:assignmentId | [views/TeachingAssignmentDetailView.vue](../../frontend/src/views/TeachingAssignmentDetailView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[api/projects](../../frontend/src/api/projects.ts#L1)、[api/submissions](../../frontend/src/api/submissions.ts#L1)、[api/teaching](../../frontend/src/api/teaching.ts#L1) |
| /campus/submissions | [views/SubmissionsView.vue](../../frontend/src/views/SubmissionsView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1)、[api/submissions](../../frontend/src/api/submissions.ts#L1) |
| /campus/submissions/:submissionId | [views/SubmissionDetailView.vue](../../frontend/src/views/SubmissionDetailView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[api/submissions](../../frontend/src/api/submissions.ts#L1) |
| /notifications | [views/NotificationsView.vue](../../frontend/src/views/NotificationsView.vue#L1) | [api/errors](../../frontend/src/api/errors.ts#L1)、[api/submissions](../../frontend/src/api/submissions.ts#L1) |
| /campus/admin/accounts | [views/CampusAdminView.vue](../../frontend/src/views/CampusAdminView.vue#L1) | [api/campus](../../frontend/src/api/campus.ts#L1)、[api/errors](../../frontend/src/api/errors.ts#L1) |

## 附录 B：全部后端业务接口定位

由当前已挂载的 `api/v1` 路由装饰器提取；路径以默认 `/api/v1` 展示，实际前缀可配置。FastAPI 自带 `/docs`、`/openapi.json` 不计入业务接口。接口存在不等于当前账号有权调用，也不等于旧兼容入口仍接受写入。

共 144 个业务接口声明。

| 方法与默认完整路径 | 用途 | 路由函数 |
|---|---|---|
| `POST /api/v1/ai/test` | 测试统一 AI Provider | [ai.test_ai_provider:19](../../backend/app/api/v1/ai.py#L19) |
| `POST /api/v1/offline-analytics/batches/{batch_id}/recommendation-applications` | 本人审阅后将重复建议提醒创建为一次任务 | [analytics.apply_recommendation:34](../../backend/app/api/v1/analytics.py#L34) |
| `GET /api/v1/offline-analytics/batches` | 查询本人已完成离线分析批次 | [analytics.list_batches:40](../../backend/app/api/v1/analytics.py#L40) |
| `GET /api/v1/offline-analytics/batches/{batch_id}` | 读取本人同批日汇总与专题 | [analytics.get_batch:45](../../backend/app/api/v1/analytics.py#L45) |
| `POST /api/v1/agents/project-analysis` | 运行项目分析 Agent | [agents.run_project_analysis_agent:52](../../backend/app/api/v1/agents.py#L52) |
| `POST /api/v1/agents/prompt` | 运行开发 Prompt Agent | [agents.run_prompt_agent:73](../../backend/app/api/v1/agents.py#L73) |
| `POST /api/v1/agents/project-review` | 运行项目审查 Agent | [agents.run_project_review_agent:94](../../backend/app/api/v1/agents.py#L94) |
| `GET /api/v1/agents/results/{request_id}` | 查询当前用户的 Agent 结果 | [agents.get_agent_result:114](../../backend/app/api/v1/agents.py#L114) |
| `POST /api/v1/auth/slider/challenge` | 获取一次性滑块挑战 | [auth.slider_challenge:27](../../backend/app/api/v1/auth.py#L27) |
| `POST /api/v1/auth/slider/verify` | 校验滑块并签发一次性登录凭证 | [auth.slider_verify:43](../../backend/app/api/v1/auth.py#L43) |
| `POST /api/v1/auth/register` | 注册用户 | [auth.register:63](../../backend/app/api/v1/auth.py#L63) |
| `POST /api/v1/auth/login` | 用户登录 | [auth.login:89](../../backend/app/api/v1/auth.py#L89) |
| `POST /api/v1/auth/change-password` | 修改当前账号密码 | [auth.change_password:114](../../backend/app/api/v1/auth.py#L114) |
| `POST /api/v1/auth/logout-all` | 撤销当前账号全部会话 | [auth.logout_all:138](../../backend/app/api/v1/auth.py#L138) |
| `POST /api/v1/auth/reset-password` | 使用一次性凭证重置密码 | [auth.reset_password:150](../../backend/app/api/v1/auth.py#L150) |
| `GET /api/v1/campus/me` | 获取本人校园身份 | [campus.campus_me:32](../../backend/app/api/v1/campus.py#L32) |
| `POST /api/v1/campus/invitations` | 签发校园邀请 | [campus.create_invitation:44](../../backend/app/api/v1/campus.py#L44) |
| `POST /api/v1/campus/invitations/redeem` | 兑换本人校园邀请 | [campus.redeem_invitation:67](../../backend/app/api/v1/campus.py#L67) |
| `GET /api/v1/campus/admin/accounts` | 查询校园账号 | [campus.list_accounts:83](../../backend/app/api/v1/campus.py#L83) |
| `PATCH /api/v1/campus/admin/accounts/{user_id}` | 变更账号或校园身份 | [campus.update_account:101](../../backend/app/api/v1/campus.py#L101) |
| `GET /api/v1/campus/admin/invitations` | 查询校园邀请 | [campus.list_invitations:126](../../backend/app/api/v1/campus.py#L126) |
| `POST /api/v1/campus/admin/invitations/{invitation_id}/revoke` | 撤销校园邀请 | [campus.revoke_invitation:141](../../backend/app/api/v1/campus.py#L141) |
| `POST /api/v1/campus/admin/accounts/{user_id}/password-resets` | 签发一次性密码重置凭证 | [campus.issue_password_reset:157](../../backend/app/api/v1/campus.py#L157) |
| `GET /api/v1/campus/admin/audits` | 查询账号管理审计 | [campus.list_audits:170](../../backend/app/api/v1/campus.py#L170) |
| `GET /api/v1/community/projects` | 浏览校园社区项目 | [community.list_community_projects:41](../../backend/app/api/v1/community.py#L41) |
| `GET /api/v1/community/projects/{project_id}` | 获取社区项目详情 | [community.get_community_project:56](../../backend/app/api/v1/community.py#L56) |
| `GET /api/v1/community/tags` | 获取社区项目标签 | [community.list_community_tags:65](../../backend/app/api/v1/community.py#L65) |
| `POST /api/v1/projects/{project_id}/publication-requests` | 申请发布或更新社区作品 | [community.request_publication:72](../../backend/app/api/v1/community.py#L72) |
| `GET /api/v1/projects/{project_id}/publication` | 查询本人项目发布进度 | [community.get_project_publication:95](../../backend/app/api/v1/community.py#L95) |
| `GET /api/v1/community/publications/mine` | 查询本人发布申请 | [community.list_my_publications:106](../../backend/app/api/v1/community.py#L106) |
| `POST /api/v1/community/publications/{publication_id}/withdraw` | 撤回社区发布 | [community.withdraw_publication:120](../../backend/app/api/v1/community.py#L120) |
| `GET /api/v1/community/moderation/publications` | 查询待审核社区作品 | [community.list_moderation_publications:137](../../backend/app/api/v1/community.py#L137) |
| `POST /api/v1/community/moderation/publications/{publication_id}/decisions` | 审核或下架社区作品 | [community.decide_publication:151](../../backend/app/api/v1/community.py#L151) |
| `POST /api/v1/community/reports` | 举报社区项目或评论 | [community.create_report:169](../../backend/app/api/v1/community.py#L169) |
| `GET /api/v1/community/governance/cases` | 查询本人相关或管理员待处理案件 | [community.list_governance_cases:186](../../backend/app/api/v1/community.py#L186) |
| `POST /api/v1/community/moderation/actions/{action_id}/appeals` | 对下架或隐藏动作申请复核 | [community.create_appeal:201](../../backend/app/api/v1/community.py#L201) |
| `POST /api/v1/community/moderation/cases/{case_id}/decisions` | 处理举报或复核 | [community.decide_governance_case:218](../../backend/app/api/v1/community.py#L218) |
| `POST /api/v1/projects/{project_id}/publish` | 旧发布入口 | [community.legacy_publish_project:236](../../backend/app/api/v1/community.py#L236) |
| `DELETE /api/v1/projects/{project_id}/publish` | 兼容撤回社区项目 | [community.legacy_unpublish_project:247](../../backend/app/api/v1/community.py#L247) |
| `POST /api/v1/projects/{project_id}/view` | 记录项目浏览 | [community.record_project_view:257](../../backend/app/api/v1/community.py#L257) |
| `GET /api/v1/projects/{project_id}/comments` | 获取项目评论 | [community.list_project_comments:266](../../backend/app/api/v1/community.py#L266) |
| `POST /api/v1/projects/{project_id}/comments` | 发表评论 | [community.create_project_comment:281](../../backend/app/api/v1/community.py#L281) |
| `DELETE /api/v1/comments/{comment_id}` | 删除自己的评论 | [community.delete_comment:293](../../backend/app/api/v1/community.py#L293) |
| `POST /api/v1/projects/{project_id}/like` | 点赞项目 | [community.like_project:303](../../backend/app/api/v1/community.py#L303) |
| `DELETE /api/v1/projects/{project_id}/like` | 取消点赞项目 | [community.unlike_project:309](../../backend/app/api/v1/community.py#L309) |
| `POST /api/v1/projects/{project_id}/favorite` | 收藏项目 | [community.favorite_project:315](../../backend/app/api/v1/community.py#L315) |
| `DELETE /api/v1/projects/{project_id}/favorite` | 取消收藏项目 | [community.unfavorite_project:321](../../backend/app/api/v1/community.py#L321) |
| `GET /api/v1/courses` | 获取我的课程 | [courses.list_courses:20](../../backend/app/api/v1/courses.py#L20) |
| `POST /api/v1/courses` | 创建课程 | [courses.create_course:37](../../backend/app/api/v1/courses.py#L37) |
| `GET /api/v1/courses/{course_id}` | 获取课程详情 | [courses.get_course:48](../../backend/app/api/v1/courses.py#L48) |
| `PUT /api/v1/courses/{course_id}` | 更新课程 | [courses.update_course:57](../../backend/app/api/v1/courses.py#L57) |
| `DELETE /api/v1/courses/{course_id}` | 见路由函数 | [courses.delete_course:73](../../backend/app/api/v1/courses.py#L73) |
| `GET /api/v1/health` | 服务健康检查 | [health.get_health:10](../../backend/app/api/v1/health.py#L10) |
| `GET /api/v1/learning/plans` | 获取学习计划列表 | [learning.list_plans:43](../../backend/app/api/v1/learning.py#L43) |
| `POST /api/v1/learning/plans` | 创建学习计划 | [learning.create_plan:60](../../backend/app/api/v1/learning.py#L60) |
| `GET /api/v1/learning/plans/{plan_id}` | 获取学习计划详情 | [learning.get_plan:71](../../backend/app/api/v1/learning.py#L71) |
| `PUT /api/v1/learning/plans/{plan_id}` | 更新学习计划 | [learning.update_plan:80](../../backend/app/api/v1/learning.py#L80) |
| `DELETE /api/v1/learning/plans/{plan_id}` | 删除学习计划 | [learning.delete_plan:95](../../backend/app/api/v1/learning.py#L95) |
| `GET /api/v1/learning/tasks` | 获取每日任务列表 | [learning.list_tasks:105](../../backend/app/api/v1/learning.py#L105) |
| `POST /api/v1/learning/tasks` | 创建每日任务 | [learning.create_task:130](../../backend/app/api/v1/learning.py#L130) |
| `GET /api/v1/learning/tasks/{task_id}` | 获取任务详情 | [learning.get_task:141](../../backend/app/api/v1/learning.py#L141) |
| `PUT /api/v1/learning/tasks/{task_id}` | 更新每日任务 | [learning.update_task:150](../../backend/app/api/v1/learning.py#L150) |
| `POST /api/v1/learning/tasks/{task_id}/complete` | 完成每日任务 | [learning.complete_task:167](../../backend/app/api/v1/learning.py#L167) |
| `DELETE /api/v1/learning/tasks/{task_id}` | 删除每日任务 | [learning.delete_task:180](../../backend/app/api/v1/learning.py#L180) |
| `GET /api/v1/learning/records` | 获取学习记录列表 | [learning.list_records:190](../../backend/app/api/v1/learning.py#L190) |
| `POST /api/v1/learning/records` | 创建学习记录 | [learning.create_record:207](../../backend/app/api/v1/learning.py#L207) |
| `GET /api/v1/learning/records/{record_id}` | 获取学习记录详情 | [learning.get_record:218](../../backend/app/api/v1/learning.py#L218) |
| `PUT /api/v1/learning/records/{record_id}` | 更新学习记录 | [learning.update_record:229](../../backend/app/api/v1/learning.py#L229) |
| `DELETE /api/v1/learning/records/{record_id}` | 删除学习记录 | [learning.delete_record:246](../../backend/app/api/v1/learning.py#L246) |
| `POST /api/v1/learning-reports` | 生成当前用户的 AI 学习报告 | [learning_reports.generate_learning_report:49](../../backend/app/api/v1/learning_reports.py#L49) |
| `GET /api/v1/learning-reports` | 查询学习报告列表 | [learning_reports.list_learning_reports:65](../../backend/app/api/v1/learning_reports.py#L65) |
| `GET /api/v1/learning-reports/{report_id}` | 查询学习报告详情 | [learning_reports.get_learning_report:88](../../backend/app/api/v1/learning_reports.py#L88) |
| `POST /api/v1/projects/{project_id}/practice-sessions` | 从固定模板创建本人实践会话 | [practice.create_practice_session:21](../../backend/app/api/v1/practice.py#L21) |
| `GET /api/v1/projects/{project_id}/practice-sessions` | 查询本人项目实践会话历史 | [practice.list_practice_sessions:42](../../backend/app/api/v1/practice.py#L42) |
| `GET /api/v1/practice-sessions/{session_id}` | 恢复查询本人实践会话绑定步骤与版本 | [practice.get_practice_session:62](../../backend/app/api/v1/practice.py#L62) |
| `POST /api/v1/practice-sessions/{session_id}/actions` | 执行本人实践会话的固定单步动作 | [practice.perform_practice_action:75](../../backend/app/api/v1/practice.py#L75) |
| `POST /api/v1/practice-sessions/{session_id}/attempts` | 追加本人固定CSV尝试，静态评审需另行明确触发 | [practice.submit_practice_attempt:97](../../backend/app/api/v1/practice.py#L97) |
| `GET /api/v1/projects` | 获取当前用户的项目列表 | [projects.list_projects:21](../../backend/app/api/v1/projects.py#L21) |
| `POST /api/v1/projects` | 创建项目 | [projects.create_project:37](../../backend/app/api/v1/projects.py#L37) |
| `GET /api/v1/projects/{project_id}` | 获取项目详情 | [projects.get_project:47](../../backend/app/api/v1/projects.py#L47) |
| `PUT /api/v1/projects/{project_id}` | 更新项目 | [projects.update_project:56](../../backend/app/api/v1/projects.py#L56) |
| `DELETE /api/v1/projects/{project_id}` | 删除项目 | [projects.delete_project:73](../../backend/app/api/v1/projects.py#L73) |
| `POST /api/v1/projects/{project_id}/context` | 从项目创建 ProjectContext | [project_context.create_project_context:35](../../backend/app/api/v1/project_context.py#L35) |
| `GET /api/v1/projects/{project_id}/context` | 读取 ProjectContext | [project_context.get_project_context:50](../../backend/app/api/v1/project_context.py#L50) |
| `PUT /api/v1/projects/{project_id}/context` | 更新 ProjectContext 并标记依赖节点过期 | [project_context.update_project_context:63](../../backend/app/api/v1/project_context.py#L63) |
| `POST /api/v1/workflows/{workflow_id}/nodes/{node_id}/context/read` | 按节点权限读取 ProjectContext | [project_context.read_workflow_node_context:86](../../backend/app/api/v1/project_context.py#L86) |
| `POST /api/v1/workflows/{workflow_id}/nodes/{node_id}/context/write` | 按节点权限写入 ProjectContext | [project_context.write_workflow_node_context:108](../../backend/app/api/v1/project_context.py#L108) |
| `GET /api/v1/statistics/today` | 查询今日平台统计 | [statistics.get_today_statistics:32](../../backend/app/api/v1/statistics.py#L32) |
| `GET /api/v1/statistics/trend` | 查询平台趋势 | [statistics.get_trend_statistics:44](../../backend/app/api/v1/statistics.py#L44) |
| `GET /api/v1/statistics/projects` | 查询项目统计 | [statistics.get_project_statistics:62](../../backend/app/api/v1/statistics.py#L62) |
| `GET /api/v1/statistics/tech-stacks` | 查询技术栈统计 | [statistics.get_technology_statistics:92](../../backend/app/api/v1/statistics.py#L92) |
| `POST /api/v1/campus/assignments/{assignment_id}/submissions` | 提交成果或追加版本 | [submissions.submit_assignment:29](../../backend/app/api/v1/submissions.py#L29) |
| `GET /api/v1/campus/assignments/{assignment_id}/submissions` | 查询指定任务的提交 | [submissions.list_assignment_submissions:49](../../backend/app/api/v1/submissions.py#L49) |
| `GET /api/v1/campus/submissions` | 查询本人提交或教师待评列表 | [submissions.list_submissions:72](../../backend/app/api/v1/submissions.py#L72) |
| `GET /api/v1/campus/submissions/pending-assignments` | 查询学生待提交或待修改任务 | [submissions.list_pending_assignments:95](../../backend/app/api/v1/submissions.py#L95) |
| `GET /api/v1/campus/submissions/{submission_id}` | 获取提交详情 | [submissions.get_submission:115](../../backend/app/api/v1/submissions.py#L115) |
| `GET /api/v1/campus/submissions/{submission_id}/versions` | 分页查询提交版本历史 | [submissions.list_submission_versions:130](../../backend/app/api/v1/submissions.py#L130) |
| `POST /api/v1/campus/submissions/{submission_id}/versions/{version_number}/feedback` | 教师退回或确认通过指定版本 | [submissions.create_feedback:153](../../backend/app/api/v1/submissions.py#L153) |
| `DELETE /api/v1/campus/submissions/{submission_id}/versions/{version_number}/project-reference` | 本人解除提交版本的项目来源关联 | [submissions.detach_project_reference:177](../../backend/app/api/v1/submissions.py#L177) |
| `GET /api/v1/notifications` | 查询本人站内通知 | [submissions.list_notifications:196](../../backend/app/api/v1/submissions.py#L196) |
| `POST /api/v1/notifications/{notification_id}/read` | 标记本人通知为已读 | [submissions.read_notification:218](../../backend/app/api/v1/submissions.py#L218) |
| `GET /api/v1/campus/classes` | 查询可访问的教学班 | [teaching.list_classes:29](../../backend/app/api/v1/teaching.py#L29) |
| `POST /api/v1/campus/classes` | 教师创建教学班 | [teaching.create_class:51](../../backend/app/api/v1/teaching.py#L51) |
| `GET /api/v1/campus/classes/{class_id}` | 获取教学班详情 | [teaching.get_class:66](../../backend/app/api/v1/teaching.py#L66) |
| `PATCH /api/v1/campus/classes/{class_id}` | 编辑或归档教学班 | [teaching.update_class:81](../../backend/app/api/v1/teaching.py#L81) |
| `GET /api/v1/campus/classes/{class_id}/members` | 查询教学班成员 | [teaching.list_members:104](../../backend/app/api/v1/teaching.py#L104) |
| `POST /api/v1/campus/classes/{class_id}/members` | 增加教学班成员 | [teaching.add_member:129](../../backend/app/api/v1/teaching.py#L129) |
| `PATCH /api/v1/campus/classes/{class_id}/members/{member_id}` | 退出或移除教学班成员 | [teaching.update_member:145](../../backend/app/api/v1/teaching.py#L145) |
| `GET /api/v1/campus/classes/{class_id}/assignments` | 查询教学班任务 | [teaching.list_assignments:167](../../backend/app/api/v1/teaching.py#L167) |
| `POST /api/v1/campus/classes/{class_id}/assignments` | 创建教学任务草稿 | [teaching.create_assignment:192](../../backend/app/api/v1/teaching.py#L192) |
| `GET /api/v1/campus/assignments/{assignment_id}` | 获取教学任务详情 | [teaching.get_assignment:210](../../backend/app/api/v1/teaching.py#L210) |
| `PATCH /api/v1/campus/assignments/{assignment_id}` | 修改教学任务 | [teaching.update_assignment:225](../../backend/app/api/v1/teaching.py#L225) |
| `POST /api/v1/campus/assignments/{assignment_id}/publish` | 发布教学任务 | [teaching.publish_assignment:248](../../backend/app/api/v1/teaching.py#L248) |
| `POST /api/v1/campus/assignments/{assignment_id}/close` | 关闭教学任务 | [teaching.close_assignment:268](../../backend/app/api/v1/teaching.py#L268) |
| `POST /api/v1/campus/assignments/{assignment_id}/archive` | 归档教学任务 | [teaching.archive_assignment:288](../../backend/app/api/v1/teaching.py#L288) |
| `GET /api/v1/users/me` | 获取当前用户 | [users.get_me:11](../../backend/app/api/v1/users.py#L11) |
| `GET /api/v1/workflows` | 获取当前用户的工作流列表 | [workflows.list_workflows:59](../../backend/app/api/v1/workflows.py#L59) |
| `POST /api/v1/workflows` | 创建工作流 | [workflows.create_workflow:82](../../backend/app/api/v1/workflows.py#L82) |
| `POST /api/v1/workflows/{workflow_id}/run` | 运行或重新生成工作流 | [workflows.run_workflow:100](../../backend/app/api/v1/workflows.py#L100) |
| `GET /api/v1/workflows/{workflow_id}/runs` | 获取 WorkflowRun 列表 | [workflows.list_workflow_runs:123](../../backend/app/api/v1/workflows.py#L123) |
| `GET /api/v1/workflows/{workflow_id}/runs/{run_id}` | 获取 WorkflowRun 详情和节点结果 | [workflows.get_workflow_run:145](../../backend/app/api/v1/workflows.py#L145) |
| `GET /api/v1/workflows/{workflow_id}/graph` | 读取完整工作流图 | [workflows.get_workflow_graph:161](../../backend/app/api/v1/workflows.py#L161) |
| `PUT /api/v1/workflows/{workflow_id}/graph` | 原子保存完整工作流图 | [workflows.replace_workflow_graph:176](../../backend/app/api/v1/workflows.py#L176) |
| `GET /api/v1/workflows/{workflow_id}/nodes` | 获取工作流节点列表 | [workflows.list_workflow_nodes:201](../../backend/app/api/v1/workflows.py#L201) |
| `POST /api/v1/workflows/{workflow_id}/nodes` | 创建工作流节点 | [workflows.create_workflow_node:217](../../backend/app/api/v1/workflows.py#L217) |
| `GET /api/v1/workflows/{workflow_id}/nodes/{node_id}` | 获取工作流节点详情 | [workflows.get_workflow_node:237](../../backend/app/api/v1/workflows.py#L237) |
| `PUT /api/v1/workflows/{workflow_id}/nodes/{node_id}` | 更新工作流节点 | [workflows.update_workflow_node:253](../../backend/app/api/v1/workflows.py#L253) |
| `DELETE /api/v1/workflows/{workflow_id}/nodes/{node_id}` | 删除工作流节点 | [workflows.delete_workflow_node:275](../../backend/app/api/v1/workflows.py#L275) |
| `GET /api/v1/workflows/{workflow_id}/edges` | 获取工作流边列表 | [workflows.list_workflow_edges:290](../../backend/app/api/v1/workflows.py#L290) |
| `POST /api/v1/workflows/{workflow_id}/edges` | 创建工作流边 | [workflows.create_workflow_edge:306](../../backend/app/api/v1/workflows.py#L306) |
| `GET /api/v1/workflows/{workflow_id}/edges/{edge_id}` | 获取工作流边详情 | [workflows.get_workflow_edge:326](../../backend/app/api/v1/workflows.py#L326) |
| `PUT /api/v1/workflows/{workflow_id}/edges/{edge_id}` | 更新工作流边 | [workflows.update_workflow_edge:342](../../backend/app/api/v1/workflows.py#L342) |
| `DELETE /api/v1/workflows/{workflow_id}/edges/{edge_id}` | 删除工作流边 | [workflows.delete_workflow_edge:364](../../backend/app/api/v1/workflows.py#L364) |
| `GET /api/v1/workflows/{workflow_id}` | 获取工作流详情 | [workflows.get_workflow:379](../../backend/app/api/v1/workflows.py#L379) |
| `PUT /api/v1/workflows/{workflow_id}` | 更新工作流 | [workflows.update_workflow:392](../../backend/app/api/v1/workflows.py#L392) |
| `DELETE /api/v1/workflows/{workflow_id}` | 删除工作流 | [workflows.delete_workflow:412](../../backend/app/api/v1/workflows.py#L412) |
| `GET /api/v1/workspace/dashboard` | 获取个人工作台聚合数据 | [workspace.get_workspace_dashboard:39](../../backend/app/api/v1/workspace.py#L39) |
| `GET /api/v1/workspace/tasks` | 获取个人任务 | [workspace.list_tasks:55](../../backend/app/api/v1/workspace.py#L55) |
| `POST /api/v1/workspace/tasks` | 创建个人任务 | [workspace.create_task:78](../../backend/app/api/v1/workspace.py#L78) |
| `POST /api/v1/workspace/tasks/{task_id}/complete` | 完成个人任务 | [workspace.complete_task:93](../../backend/app/api/v1/workspace.py#L93) |
| `GET /api/v1/workspace/projects` | 获取工作台项目进度 | [workspace.list_workspace_projects:106](../../backend/app/api/v1/workspace.py#L106) |
| `GET /api/v1/workspace/projects/{project_id}` | 获取工作台项目详情 | [workspace.get_workspace_project:122](../../backend/app/api/v1/workspace.py#L122) |
| `GET /api/v1/workspace/records` | 获取个人学习记录 | [workspace.list_learning_records:137](../../backend/app/api/v1/workspace.py#L137) |
| `POST /api/v1/workspace/records` | 保存学习记录 | [workspace.create_learning_record:154](../../backend/app/api/v1/workspace.py#L154) |

## 附录 C：数据库表与模型位置

静态提取 ORM 表声明，包括关联表；代表源码定义，不代表本次连接数据库核验了实际表结构。具体字段和约束请打开模型。

共 40 个表声明。

| 表名 | 模型/声明位置 |
|---|---|
| `ai_requests` | [AIRequest:18](../../backend/app/models/ai.py#L18) |
| `ai_results` | [AIResult:75](../../backend/app/models/ai.py#L75) |
| `analytics_batches` | [AnalyticsBatch:13](../../backend/app/models/analytics.py#L13) |
| `analytics_daily_metrics` | [AnalyticsDailyMetric:42](../../backend/app/models/analytics.py#L42) |
| `campus_memberships` | [CampusMembership:31](../../backend/app/models/campus.py#L31) |
| `campus_invitations` | [CampusInvitation:59](../../backend/app/models/campus.py#L59) |
| `password_resets` | [PasswordReset:96](../../backend/app/models/campus.py#L96) |
| `account_audits` | [AccountAudit:118](../../backend/app/models/campus.py#L118) |
| `comments` | [Comment:76](../../backend/app/models/community.py#L76) |
| `likes` | [Like:121](../../backend/app/models/community.py#L121) |
| `favorites` | [Favorite:148](../../backend/app/models/community.py#L148) |
| `project_views` | [ProjectView:175](../../backend/app/models/community.py#L175) |
| `community_publications` | [CommunityPublication:201](../../backend/app/models/community.py#L201) |
| `community_publication_versions` | [CommunityPublicationVersion:263](../../backend/app/models/community.py#L263) |
| `community_governance_actions` | [CommunityGovernanceAction:313](../../backend/app/models/community.py#L313) |
| `community_governance_cases` | [CommunityGovernanceCase:362](../../backend/app/models/community.py#L362) |
| `courses` | [Course:15](../../backend/app/models/course.py#L15) |
| `learning_plans` | [LearningPlan:45](../../backend/app/models/learning.py#L45) |
| `daily_tasks` | [DailyTask:90](../../backend/app/models/learning.py#L90) |
| `learning_records` | [LearningRecord:144](../../backend/app/models/learning.py#L144) |
| `learning_reports` | [LearningReport:191](../../backend/app/models/learning.py#L191) |
| `practice_sessions` | [PracticeSession:38](../../backend/app/models/practice.py#L38) |
| `practice_attempts` | [PracticeAttempt:88](../../backend/app/models/practice.py#L88) |
| `practice_events` | [PracticeEvent:126](../../backend/app/models/practice.py#L126) |
| `project_tags`（关联表） | [backend/app/models/project.py:36](../../backend/app/models/project.py#L36) |
| `projects` | [Project:61](../../backend/app/models/project.py#L61) |
| `tags` | [Tag:147](../../backend/app/models/project.py#L147) |
| `practice_recommendation_applications` | [PracticeRecommendationApplication:13](../../backend/app/models/recommendation.py#L13) |
| `submissions` | [Submission:23](../../backend/app/models/submission.py#L23) |
| `submission_versions` | [SubmissionVersion:43](../../backend/app/models/submission.py#L43) |
| `feedback` | [Feedback:67](../../backend/app/models/submission.py#L67) |
| `notifications` | [Notification:87](../../backend/app/models/submission.py#L87) |
| `teaching_classes` | [TeachingClass:36](../../backend/app/models/teaching.py#L36) |
| `class_memberships` | [ClassMembership:68](../../backend/app/models/teaching.py#L68) |
| `teaching_assignments` | [TeachingAssignment:128](../../backend/app/models/teaching.py#L128) |
| `users` | [User:17](../../backend/app/models/user.py#L17) |
| `workflows` | [Workflow:40](../../backend/app/models/workflow.py#L40) |
| `workflow_nodes` | [WorkflowNode:77](../../backend/app/models/workflow.py#L77) |
| `workflow_edges` | [WorkflowEdge:116](../../backend/app/models/workflow.py#L116) |
| `workflow_runs` | [WorkflowRun:161](../../backend/app/models/workflow.py#L161) |
