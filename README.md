# ScholarHub · 高校项目实践与学习分析平台

**毕业设计题目｜基于 Spark 的高校项目实践过程分析与可视化系统设计与实现**

学生改对了一道题，换一道题还会犯同样的错吗？ScholarHub 把练习、正式交版、教师评阅和逐点判题连起来。任课教师可以从班级图表回到具体作业，核对学生改了哪一版、哪些测试点恢复通过，以及同一知识点在下一道题的表现。

[启动项目](#启动项目) · [答辩演示路线](#答辩演示路线) · [业务流程与截图](#业务流程与截图) · [系统架构](#系统架构) · [双语言判题](#双语言判题) · [Spark 分析](#spark-分析) · [复核与排障](#复核与排障)

![任课教师查看演示班的退回问题分布、涉及学生人数与各类问题的下一版去向](docs/screenshots/spark-overview.png)

> **图中数据来自隔离演示班。** 两名测试学生分别使用 Python 和 Java，完成两道作业，共形成 4 份作业、7 个正式版本、7 次容器判题、45 条逐点结果。页面数据经过 Spark 计算、校验、发布和教师查询。账号及评阅内容均为演示用。样本用于复核统计规则，不代表真实教学成效。

## 答辩演示路线

建议准备两个独立浏览器会话，一个登录教师，一个登录学生。先打开已发布的班级分析，再沿着一份作业回看证据。全新数据库没有演示账号或预置批次，需按下文建立班级并生成数据。

| 环节 | 页面操作 | 可以当场核对什么 |
| --- | --- | --- |
| 1 · 提出问题 | 教师进入教学班，打开「退回问题分布」 | 这张图属于哪个班、哪个批次，截止到什么时间 |
| 2 · 布置任务 | 从项目库选「去掉最高与最低分」，设截止时间，发布 | 师生看到相同的题意和公开样例 |
| 3 · 保存与交版 | 学生进入工作台，保存两次，只选择第二次交作业 | 教师只收到一个正式版本，未交的草稿仍属个人 |
| 4 · 退回与重交 | 教师查看公开失败点、选择退回原因，学生修正后再交 | 旧版代码、判题和评阅保留，新版单独记录 |
| 5 · 分析与追溯 | 手动刷新批次，比较首版与全部相邻版本，再查看跨题表现 | 人数、退回次数、点对数的分母各不相同，明细可以回到原提交 |

**适合现场讲解的反例**　输入 `[6, 8, 8, 3]`，去掉一个最高分 8 和一个最低分 3，剩余 6 和 8，答案是 **14**。误删所有最高分会得到 6。这个错误和「筛选低于阈值的数」中擅自去重，都能检验“重复元素的处理”。只有明确考查这一点的用例才参与跨题比较。

## 当前功能

| 使用者 | 主要功能 |
| --- | --- |
| 个人用户 | 注册登录、个人项目、学习任务与记录、项目库、练习历史、个人离线分析 |
| 学生 | 进入教学班任务、选择语言、保存尝试、确认交版、看公开失败信息和教师反馈、修改重交 |
| 任课教师 | 建班和维护成员、从题库布置任务或自定义文字与仓库作业、评阅具体版本、多选退回原因、查班级分析 |
| 校园管理员 | 初始化校园身份、签发邀请、管理账号。班内作业仍受任教关系约束 |
| 社区用户与审核人员 | 项目申请公开、审核、点赞、收藏、评论、举报和处理 |
| 配置了模型服务的用户 | 按需使用项目规划、Python 练习提示和代码讲解。未配置密钥也可演示教学主流程 |

个人分析和班级分析分别发布。学生本人结束实践、浏览器自测通过、服务器测试通过、教师确认通过是四种不同的事实。注册账号不会自动得到校园权限或历史批次。

## 业务流程与截图

### 创建教学班和发布作业

校园管理员签发身份邀请，师生领取后重新登录。教师从「我的任教班」进入班级，按校园身份编号添加成员，创建任务草稿并发布。可在任务页查看每名学生当前提交的版本和评阅状态。

| 班级成员与任务列表 | 教师查看已发布作业 |
| --- | --- |
| [![演示班的教师、两名学生和任务入口](docs/screenshots/classroom.png)](docs/screenshots/classroom.png) | [![去掉最高与最低分的题目要求、截止时间和学生成果](docs/screenshots/assignment.png)](docs/screenshots/assignment.png) |

### 练习和正式提交

学生从任务页点「开始做题」。工作台使用 CodeMirror，切换语言时保留各自草稿。Python 可以在浏览器用 Pyodide 运行公开样例，Java 在交版后由隔离环境编译。下图另用「隐藏学号中段」展示 Java 起始代码，这次练习未计入图中的两题分析。

![Java 工作台左侧为函数约定与公开样例，右侧为语言切换和代码编辑器](docs/screenshots/editor.png)

一次练习会话允许保存多次。学生确认「用这版代码交作业」后，后端校验本人、班级、任务、截止时间和题目版本，从选中的保存记录生成正式快照。后续编辑私人项目不会改写已交内容。重复发送同一请求沿用请求标识。

### 教师评阅和版本对照

同一份「去掉最高与最低分」作业，首版仅通过 **3 / 7**，公开样例显示预期 14、实际 6。教师标注问题并退回。学生重交后通过 **7 / 7**，教师再确认通过。展开对应版本可以核对当时交出的内容。截图折叠了代码。

![同一份作业的第二版已通过，第一版仍保留原判题结果、公开失败样例和退回原因](docs/screenshots/versions.png)

## 系统架构

```mermaid
flowchart TB
    UI["浏览器 · Vue 3 / CodeMirror / ECharts"] -->|"登录、交版、评阅、看板"| API["Windows · FastAPI"]
    UI -->|"Python 公开样例"| LOCAL["浏览器内 Pyodide"]
    API -->|"提交版本和待判任务同事务写入"| DB[("MySQL 8")]
    W["WSL 2 · 独立判题进程"] <-->|"本机管道"| B["Windows · 受限数据库连接"]
    B <-->|"领取任务、写回结果"| DB
    W -->|"逐点隔离执行"| C["Docker · Python / Java 21"]
    DB -->|"按班级和 UTC 截止时间抽取"| S["去标识快照"]
    S --> SP["WSL 2 · PySpark / Spark SQL"]
    SP --> V["校验统计口径和明细"]
    V -->|"追加有效批次"| DB
```

| 数据层次 | 如何关联 | 计数规则 |
| --- | --- | --- |
| 保存的练习尝试 | `request_payload.practice_attempt_id` 指向明确选交的尝试 | 班级只计被正式引用的不同保存记录 |
| 正式作业版本 | `submission_id` 与 `version_number` 定位同一作业的版本，`submission_versions.id` 唯一标识该版 | `practice_snapshot` 固定题目、语言和代码，旧记录缺失关联时保持未知 |
| 判题运行 | `judge_runs.submission_version_id` 指向正式版本 | 重判保留历史，同版多次运行不增加交版数 |
| 单次运行的测试点 | `judge_case_results.run_id` 和 `test_id` | 先确定截止时有效运行，再取其逐点结果 |
| 班级统计 | `class_review_batches.metrics` 保存汇总和明细索引 | 按班、批次和权限读取，旧数组批次仍可查看原指标 |

## 启动项目

### 已配置的 Windows 电脑

在仓库根目录打开 PowerShell，或双击 [一键启动.cmd](一键启动.cmd)。下面两种启动方式任选其一。

```powershell
# 常规启动，检查 MySQL、WSL、Java、PySpark 和前后端，成功后打开登录页
.\一键启动.cmd

# 只演示网页和业务 API，跳过 WSL 检查，不自动打开浏览器
.\一键启动.cmd -SkipWsl -NoBrowser
```

[登录页](http://127.0.0.1:5173/login) · [后端健康检查](http://127.0.0.1:8000/api/v1/health) · [FastAPI 接口文档](http://127.0.0.1:8000/docs)

[启动器](scripts/Start-ScholarHub.ps1) 默认使用 `MySQL80` 和 `Ubuntu-24.04`，可用 `-MySqlServiceName`、`-WslDistribution` 指定本机名称。它会复用可用的项目服务。镜像构建、判题进程和 Spark 批次各自独立，启动网页不会自动执行这三项。

### 新电脑首次配置

| 范围 | 演示环境 | 用途 |
| --- | --- | --- |
| Windows 基础服务 | Git、MySQL 8、Python 3.12、Node.js 22、pnpm 11 | 前后端及业务数据 |
| WSL 2 / Ubuntu 24.04 | Python 3、OpenJDK 17、PySpark 4.2.0 | 本地 Spark SQL 计算 |
| Docker Desktop 的 Ubuntu 集成 | Python 3.12.12、Temurin JDK 21.0.9 容器 | 五题双语言正式判题，按需启用 |

**第一步 · 获取代码和依赖**　在 Windows PowerShell 执行。保留脚本的 LF 换行，便于 WSL 读取。

```powershell
git clone -c core.autocrlf=input https://github.com/lengchang-haoyuan/AI-Assisted-Campus-Learning-and-Code-Practice-Platform.git ScholarHub
Set-Location ScholarHub
py -3.12 -m venv backend\.venv
& .\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
if (!(Test-Path .\backend\.env)) { Copy-Item .\backend\.env.example .\backend\.env }
Push-Location frontend
pnpm install --frozen-lockfile
Pop-Location
```

**第二步 · 初始化空库**　在根目录用获授权的数据库账号打开 MySQL 客户端，例如 `mysql --default-character-set=utf8mb4 -u root -p`。先确认目标实例没有同名业务库，再在客户端执行以下命令。[新装脚本](backend/schema.sql) 会创建并选中 `scholarhub`。

```sql
SOURCE backend/schema.sql
SELECT DATABASE();
SHOW TABLES;
```

已有数据时先备份，按[现有库升级说明](analytics/CLASS_REVIEWS.md#启用)核对缺少的迁移。不要对已有库重放新装脚本或重复执行迁移。业务应用使用仅获目标库所需权限的本机账号。

**第三步 · 填写本机配置**　编辑 `backend/.env`，字段见 [配置模板](backend/.env.example)。不要提交本机配置、密钥、数据库备份或真实学生记录。

| 配置项 | 填写方式 |
| --- | --- |
| `DATABASE_URL` | `mysql+pymysql://用户名:编码后的密码@127.0.0.1:3306/scholarhub?charset=utf8mb4`，密码中的保留字符需做 URL 编码 |
| `JWT_SECRET` | 独立随机密钥，至少 32 个字符。可在本机用 `py -3.12 -c "import secrets; print(secrets.token_urlsafe(48))"` 生成 |
| `DEEPSEEK_API_KEY` | 仅调用外部模型时配置。答辩可留空，注意数据授权和调用费用 |
| `JUDGE_ENABLED` | 默认 `false`，需要正式判题时按下文完成配置再开启 |
| `JUDGE_DATABASE_URL` | 判题专用本机受限账号，与业务连接指向同一个获准数据库 |

**第四步 · 启动和建班**　现在可以运行网页模式。需要分开查看日志时，改用两个 PowerShell 窗口，均从仓库根目录开始。

```powershell
# 窗口 A
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# 窗口 B
Set-Location frontend
pnpm run dev
```

首次建校时先注册一个本人管理的账号，核实其用户主键。仅在尚无校园管理员的新环境中，由部署人员在根目录执行一次初始化。

```powershell
$adminId = [int](Read-Host "已核实的管理员用户 ID")
Push-Location backend
.\.venv\Scripts\python.exe -m app.cli.init_campus_admin --user-id $adminId --reason "首次初始化演示校园管理员"
Pop-Location
```

管理员重新登录，在账号管理为演示师生签发邀请。师生各自注册、领取对应校园身份并重新登录。教师建班、加学生、发布作业后，学生才能从班级入口提交。禁止教师自评，其他班级和无关私人草稿不在任课教师的读取范围内。

## 双语言判题

[原项目库](backend/app/practice/exercises.json) 保留 60 道标准题。以下五题共用题干、测试编号和预期结果，语言差异由[题目模板](backend/app/practice/templates.py)处理。`py-` 是历史题号，不能据此前缀判断提交语言。其余标准题仍走 Python 练习和交版流程，自定义任务不登记判题。

| 题号 | 题目 | 重点 |
| --- | --- | --- |
| `py-leap` | 判断闰年 | 整百年与四百年的例外 |
| `py-mask` | 隐藏学号中段 | 最短长度、前导零和 Unicode 码点 |
| `py-normalize` | 规范课程编号 | 空字符串、制表符与空白规则 |
| `py-below` | 筛选低于阈值的数 | 严格小于、顺序和重复值 |
| `py-trim-total` | 去掉最高与最低分 | 每端只去掉一次、全部相等和并列最高 |

### 准备和启停

1. 按[判题部署说明](backend/judge/README.md)准备 Docker Desktop 的 WSL 2 集成、受限账号及[判题配置](backend/judge/config.env.example)。从 Windows 仓库根目录执行 `wsl.exe -d Ubuntu-24.04`，进入 Ubuntu。
2. 在 Ubuntu 中执行下面的准备命令。答辩前完成下载和构建，执行学生代码时使用本机缓存。
3. 需要登记新任务时，在 Windows 填好专用连接，设置 `JUDGE_ENABLED=true` 并重启 FastAPI，然后在 Ubuntu 单独启动判题进程。

```bash
# Ubuntu，当前目录为仓库根目录。以下准备工作只需在首次部署或更换镜像时执行
cd backend
docker version
docker pull python:3.12.12-slim-bookworm
docker pull eclipse-temurin:21.0.9_10-jdk-jammy
sh judge/build.sh
python3 -m tests.verify_judge_images
```

```bash
# Ubuntu，当前目录为 backend
sh judge/worker.sh start
sh judge/worker.sh status
# 演示结束时再执行
sh judge/worker.sh stop
```

开关关闭时不登记新任务，开启后也不会自动补判旧作业。开启登记但进程暂停时，已交作业仍可评阅。恢复进程后继续处理积压。网页「版本与反馈」分别显示状态、通过数、排队、编译和执行时间，以及可公开的失败诊断。

**执行边界**　Java 在容器中编译，单个测试点使用独立容器。判题进程在容器外比较实际值和预期值。学生容器关闭外网、使用非特权用户、只读根文件系统和临时目录，限制 CPU、内存、进程数、时间和输出。容器不接收数据库凭据、宿主目录或 Docker 套接字。此配置面向单机演示。服务端测试向量随源码提供，公开仓库中的题目不能当作保密考试题库。

## Spark 分析

### 先看两种不同的变化

**教师退回的问题是否再次出现？**　[评阅 SQL](analytics/class_reviews.sql) 先在同一份提交内按版本号和稳定主键排序，用窗口函数查找相邻版本，再展开去重后的多选标签。首版到第二版按作业份数统计，全部相邻版本按退回事件统计。不同标签可指向同一份作业，不能直接相加。

| 下一版去向 | 是否进入同类问题重复率的分母 |
| --- | --- |
| 已通过 | 是 |
| 同类仍在，含新旧问题并存 | 是，同时进入分子 |
| 仅退回其他问题 | 是 |
| 未重交、已交待评、缺版或标签不明等无法判定的情况 | 否，分别列出 |

例如 4 份首版带有同一标签，第二版分别为通过、同类退回、待评和未交。可判定的只有 2 份，所以重复率为 **1 / 2**，未重交为 **1 份**。原标签未再出现也可能意味着教师改标了其他问题。重交中位数从退回时刻算到下一版提交，未重交不计为零秒。

**客观测试是否修复，换题后还会出错吗？**　[判题 SQL](analytics/class_judging.sql) 单独汇总逐点记录，避免多选标签与多个测试点相乘。每个正式版本只取截止时最后一次已完成的有效运行，按完成时间和运行主键排序。

- **同题修复率**取失败转通过数，除以失败转通过与失败仍失败之和。需版本连续、题号、题目版本、测试集、语言和测试点一致。通过转失败、持续通过和不可比另列。
- **跨题复现率**只观察同班同一学生、同语言、同知识点。先前有必要点失败，修复版全部必要点通过，才形成一次修复。按提交时间和版本主键寻找截止前下一道不同题的首次可比表现。
- 编译失败、运行异常、缺失必要点或没有后续可比版本，不能推断知识点掌握情况。分母为空显示「暂无样本」。

下图的“重复元素的处理”有 **8 对**错误测试点转为通过。按修复版本和知识点去重后，有 **3 次**修复，后续跨题 **1 次失败、1 次通过、1 次无证据**。复现率为 **1 / 2**。这也解释了为什么同题修复率达到 100% 时，换题仍可能出错。

[![同一批次的教师标签统计、正式判题变化和修复后的跨题表现](docs/screenshots/spark-report.png)](docs/screenshots/spark-report.png)

### 手动更新一个班级

首次准备 Spark 时，在 **Ubuntu** 安装 Java 和 PySpark，已有对应环境可跳过。这里的 Java 供 Spark 使用，与学生 Java 容器相互独立。

```bash
sudo apt update
sudo apt install -y python3-venv openjdk-17-jdk-headless
python3 -m venv ~/scholarhub-analytics/.venv
~/scholarhub-analytics/.venv/bin/python -m pip install pyspark==4.2.0
java -version
~/scholarhub-analytics/.venv/bin/python -c "import pyspark; print(pyspark.__version__)"
```

在 **Windows PowerShell 仓库根目录**执行以下命令。先确认 `backend/.env` 指向获准写入统计批次的库。每次选择一个班级和一个新批次名，Windows 与 WSL 共用项目目录。

```powershell
$classId = [int](Read-Host "当前教学班 ID")
$job = "class-$classId-$(Get-Date -Format yyyyMMddHHmmss)"
$env:PYTHONPATH = "$PWD/backend;$PWD"
$python = ".\backend\.venv\Scripts\python.exe"
& $python -m analytics.class_reviews extract --class-id $classId --job-id $job
if ($LASTEXITCODE) { throw "抽取失败" }
wsl.exe -d Ubuntu-24.04 -- bash -lc "export SPARK_LOCAL_IP=127.0.0.1; ~/scholarhub-analytics/.venv/bin/python -m analytics.class_reviews compute --job-id $job"
if ($LASTEXITCODE) { throw "计算失败" }
& $python -m analytics.class_reviews publish --job-id $job
if ($LASTEXITCODE) { throw "发布失败" }
```

1. **抽取**　以 UTC 截止时间冻结班内已发生的事件。快照只保留班内去标识键、版本、标签和结构化测试事实，排除姓名、联系方式、代码、评语正文、测试输入和答案。
2. **计算**　Spark 对正式版本和逐点记录分别计算。没有判题数据时仍能统计教师评阅。个人学习与个人练习沿用各自的离线流程。
3. **发布**　校验版本、分类总数、比例分母和明细引用后追加批次。刷新失败时保留上次有效结果。教师重新打开「退回问题分布」，核对批次和本地时间，按作业及起始版本筛选。
4. **追溯**　任课教师可查询本班汇总和按批次分页的明细引用。具体版本和评语由业务接口重新鉴权。统计按批次更新，新提交不会立即改变已发布图表。

```text
GET /api/v1/campus/classes/{class_id}/review-metrics
GET /api/v1/campus/classes/{class_id}/review-metrics/{job_id}/details?kind=transfers&knowledge_id=duplicates&outcome=failed_again
```

[完整指标字典、截止时间和明细查询](analytics/CLASS_REVIEWS.md) · [班级快照抽取](analytics/class_review_source.py) · [发布前校验](analytics/class_review_validation.py)

## 复核与排障

| 要复核的内容 | 入口与预期 |
| --- | --- |
| 前端类型与打包 | 在 `frontend` 运行 `pnpm run build`，依次执行 vue-tsc 和 Vite |
| 双语言镜像 | 在 Ubuntu 的 `backend` 运行 `python3 -m tests.verify_judge_images`，验证五题的正确解、错误解与资源限制 |
| 任务恢复与旧版兼容 | 按[隔离判题验收](backend/judge/README.md#4-最小验收和取数)使用获授权的本机测试实例，创建临时库和受限账号 |
| Spark 计算、权限和失败保护 | 按[班级隔离验收](analytics/CLASS_REVIEWS.md#隔离验收)运行测试。使用一条脱敏容器记录和构造样本，检查旧批次、错误发布、权限与指标 |

| 现象 | 优先检查 |
| --- | --- |
| 一键启动中断 | 查看 `%LOCALAPPDATA%\ScholarHub\startup`，核对 MySQL 服务名、虚拟环境、前端依赖以及 8000、5173 端口的服务归属 |
| 网页能访问，WSL 检查失败 | 用 `wsl.exe -l -v` 核对发行版，检查上面的 Java 与 PySpark 命令。只看业务网页可以加 `-SkipWsl` |
| 已交版但没有判题结果 | 确认属于五道适配题、提交时已开启登记、FastAPI 已重启。排队时查看 Docker Server、镜像和判题进程状态 |
| 教师看不到班级数据 | 核对任教关系、登录会话、班级编号、批次截止时刻和发布结果。只有保存草稿不会产生正式提交 |
| 图表与刚刚的操作不一致 | 查看批次和筛选条件，核对是否已重新抽取、计算和发布。旧批次缺少新增指标时只展示原有数据 |

### 源码导航

| 方向 | 入口 |
| --- | --- |
| 页面与实践工作台 | [Vue 页面](frontend/src/views/) · [工作台](frontend/src/views/PracticeWorkbenchView.vue) · [班级分析](frontend/src/views/ClassReviewMetricsView.vue) |
| 教学业务 | [练习](backend/app/services/practice.py) · [教学班](backend/app/services/teaching.py) · [作业提交](backend/app/services/submission.py) |
| 判题与隔离 | [任务读写](backend/app/repositories/judge.py) · [进程入口](backend/judge/worker.py) · [容器限制](backend/judge/sandbox.py) |
| 离线分析 | [班级作业入口](analytics/class_reviews.py) · [个人学习 SQL](analytics/learning_process.sql) · [个人实践 SQL](analytics/practice_process.sql) |
| 部署与结构 | [Windows 启动器](scripts/Start-ScholarHub.ps1) · [新装结构](backend/schema.sql) · [增量迁移](backend/migrations/) |

请保留 `开发相关文档/阶段报告/AI大数据改造/V2` 目录。个人离线分析与部分测试会读取其中的受控样例和索引。本地整理的项目介绍、任务书、开题报告、答辩稿和 PPT 另存于 `资料文档`，运行公开仓库无需这些个人材料。
