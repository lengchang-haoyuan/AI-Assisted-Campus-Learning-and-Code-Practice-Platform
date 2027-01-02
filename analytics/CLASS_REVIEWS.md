# 从项目库布置作业与查看班级问题分布

## 启用

全新安装使用 `backend/schema.sql`。已有库沿用 [退回标签及批次](../backend/migrations/20261228_class_reviews.sql)、[提交快照](../backend/migrations/20261228_class_practice.sql)、[判题运行](../backend/migrations/20261229_judge_runs.sql) 和 [判题进程](../backend/migrations/20261229_judge_worker.sql) 的结构。第三阶段没有新增迁移。即使判题表为空，也可以更新教师统计。旧反馈空标签显示为未分类，自定义任务仍可提交文字和仓库链接。

1. 管理员从账号管理签发教师邀请，或把已有校园身份调整为教师。身份变化后需重新登录。可在指定教学班将原学生成员设为教师，历史提交仍归本人，不能自评。
2. 教师进入“我的任教班”建班，添加学生。在“新建任务”中从项目库选题，填写截止时间，保存草稿后发布。题目来自项目库同一份 [Python 练习](../backend/app/practice/exercises.json)。
3. 学生从班级任务进入“开始做题”，保存代码，选择版本并确认交作业。教师可在作业列表评阅。退回需选问题并写意见。学生根据反馈修改代码，提交新版本。
4. 任课教师从班级或任务进入“退回问题分布”。下方表格可点开每类对应的提交与原评语。页面展示最近一次已发布批次，新的提交或反馈需再更新。

## 手动更新

在项目根目录运行 PowerShell。使用项目后端的 Python 环境和 WSL 中已有的 PySpark 环境。两个环境需访问同一项目目录，按本机配置调整解释器路径和班级编号。班级编号见教学班页面地址。

```powershell
$classId = 7
$job = "class-$classId-$(Get-Date -Format yyyyMMddHHmmss)"
$env:PYTHONPATH = "$PWD/backend;$PWD"
$python = ".\backend\.venv\Scripts\python.exe"
& $python -m analytics.class_reviews extract --class-id $classId --job-id $job
if ($LASTEXITCODE) { throw "抽取失败" }
wsl.exe -d Ubuntu-24.04 -- bash -lc "export SPARK_LOCAL_IP=127.0.0.1; ~/scholarhub-analytics/.venv/bin/python -m analytics.class_reviews compute --job-id $job"
if ($LASTEXITCODE) { throw "计算失败" }
& $python -m analytics.class_reviews publish --job-id $job
```

上述命令操作后端配置指向的库，发布前确认目标库已获授权。每班每次使用新批次名。默认取 MySQL UTC 当前时刻，也可给 extract 追加 `--cutoff 2026-12-30T06:27:34Z`。纳入已发生的提交、评阅、运行完成事件，含截止时刻。页面显示浏览器本地时间。原有个人分析独立运行。

每个问题分别按全班、作业、作业版本去重统计学生。多选可同时计入不同问题，不能把各类人数相加。连续两版按同一份作业相邻两次退回中共有的标签统计，以后一版归组，组内按作业提交去重。未分类不推断连续问题。重交耗时从退回到下一版提交，未重交单列且不计入中位数。


## 班级演变指标字典

口径 `class-evolution-v1`。本机 `tmp/class-reviews/snapshots/<job>` 保留 manifest、versions.jsonl、points.jsonl 和 metrics.json。抽取见 [class_review_source.py](class_review_source.py)。班内成员主键只作为本班 student_id，跨班不拼接。每行正式版本由 submission_id、version_number 和 version_id 定位，作业由 assignment_id 定位。关联的 attempt_key 采用同班首次引用该保存记录的正式版本主键，不导出私人尝试 UUID。只有显式引用的保存记录才计数。未选交的草稿、浏览器本地运行没有班级事实，不能推算。题库只投影测试点编号、知识点和是否跨题共用，快照没有测试输入、期望答案、账号、代码、评语或判题报告正文。

四种汇总层级均用 assignment_id 与 version_number 区分。两者空为全班全部版本，只填一项为该作业或全班该起始版本，两者都填为作业内指定版本。先聚合再展示，禁止相加不同层级。

### 教师退回

[class_reviews.sql](class_reviews.sql) 先按班级和作业提交分区，使用版本号、版本主键排序，lag、lead 后去重展开标签。首版看 version_number=1，每类每份作业一次。全部相邻版本看 version_number 为空，每次退回都是一个起点，最后一次退回也保留。学生数 students、退回次数 returns、归入后一版的 repeated、重交中位秒数 median_seconds、未重交 outstanding 继续提供。未交或缺版不取耗时，空中位数为 null。多选跨类别不可相加。

| 字段 | 判定 |
|---|---|
| outstanding | 截止时没有更高版本 |
| pending | 连续下一版已交，尚无截止内评阅 |
| accepted | 起点有分类，下一版通过 |
| same_issue | 下一版仍有原标签，同时新增其他标签也只归此项 |
| other_only | 下一版退回有分类，原标签未出现 |
| unknown | 发现跳版，或已有下一版评阅但起点或退回标签不明 |
| comparable | accepted + same_issue + other_only |
| repeat_rate / accepted_rate / unmarked_rate | 分别用 same_issue、accepted、accepted + other_only 除以 comparable |

六个去向之和为 returns。未分类 unclassified 不推断已纠正。未再标记只代表下一版标签变化。所有比例均为 0 至 1 的小数，分母为空返回 null，页面显示暂无样本。

### 正式判题与跨题表现

[class_judging.sql](class_judging.sql) 在独立视图处理正式版本、逐点结果和跨题观察，不与展开的教师标签相乘。

| 结果 | 统计单位与字段 |
|---|---|
| evolution.versions | submissions 为作业份数，versions 为正式版本数，linked_saves 为不同的已选保存数，runs 为截止内结束的运行数。课堂 accepted、returned、pending 合计为版本数 |
| 有效判题 | 同一版本按 completed_at、运行主键倒序取最后一条 completed。平台故障不覆盖有效结果。scored 为具备完整逐点记录，unjudged 为尚无终态，compile_error 为编译失败，platform_error 为仅平台失败，incomparable 为元数据或点集不匹配。五项互斥。compile_failures 与 platform_failures 按运行次数另计 |
| 相邻版本 | 起始版本的 pair_state 区分 no_next、gap、unavailable、different、matched。incomparable_pairs 统计中间三种。仅版本连续、题号、题目版本、测试集版本与语言相同的 matched 进入逐点比较 |
| evolution.points | 同一测试点两端均为 passed 或 wrong_answer 时分别计 fixed、still_failed、regressed、kept_pass，其他结果计入点对 incomparable。failed_pairs = fixed + still_failed，fix_rate = fixed / failed_pairs |
| evolution.transfers | 按成功修复所在作业和版本归组。repairs = failed_again + passed + no_followup，observed = failed_again + passed，recurrence_rate = failed_again / observed。observed_students 为同一分组中有后续可比表现的去重学生数，同一学生的多次观察只算一人，旧批次缺失时显示未统计 |

跨题只取题库中至少两题共用的知识点，当前为 duplicates。每次相邻修复按修复版本和知识点去重，要求此前至少一个必要点错误，修复后全部必要点通过。任何必要点缺失、运行异常、超时或资源超限都不用于推断该知识点。观察到批次截止，按提交时间、正式版本主键递增找同班同一人、同语言、同知识点、不同题号的首次可比版本。跳过不可比版本，找不到时单列无后续证据。后续失败仅描述表现，不能据此推断干预效果或全班薄弱点。

## 按权限读取

原任课教师 GET `/api/v1/campus/classes/{class_id}/review-metrics` 默认返回本班最新批次，传入 `?job_id={job_id}` 时只查本班指定批次。保留原 metrics，补充 evolution 与 knowledge。旧数组批次没有新统计，前端仍显示原指标。新版 class_review_batches.metrics 以对象存储 metrics、evolution、details，单独的明细索引不随汇总下发。旧评语入口 `/{job_id}/{metric}` 继续按汇总行下标分页，从业务库取评语。发布前校验快照、版本与标签索引、分类守恒及比例分母。只在通过后插入一个新批次，失败沿用原批次，按截止时刻和批次主键倒序读取。

给上述汇总路径追加 `/{job_id}/details`，每页 20 项。kind 取 versions、issues、points 或 transfers。可选 assignment_id、submission_id、version_number、issue、knowledge_id、outcome、page。学生名由业务端按当前页的提交编号和班级关联读取，不写入 Spark 快照。返回 version、previous、following 等正式版本引用，隐藏点不显示点号。详情页根据 submission_id 和 version_number 通过原作业接口重新鉴权。示例为本班教师已有会话下的相对路径，替换班级与批次名后使用。

```text
GET /api/v1/campus/classes/201/review-metrics/{job_id}/details?kind=issues&version_number=1&issue=logic&outcome=same_issue
GET /api/v1/campus/classes/201/review-metrics/{job_id}/details?kind=points&knowledge_id=duplicates&outcome=fixed&page=1
GET /api/v1/campus/classes/201/review-metrics/{job_id}/details?kind=transfers&knowledge_id=duplicates&outcome=failed_again
```

### 从图表定位交版

从教学班或已发布任务打开“退回问题分布”，选择“首次退回”，按“同类问题仍在”展开，进入 V1 → V2 对照。退回去向和测试点对按起始版本筛选，修复后的跨题情况按对应修复版本筛选，例如 V1 → V2 对应 V2 修复。全部相邻版本保留按后一版归组的连续两版指标。返回时沿用原批次与明细页码，主动读取最新批次时清空明细选择。

在批次下查询某份作业首版到第二版的逐点变化，可使用下列相对路径。公开点返回编号，隐藏点只展示知识点和变化。代码与评语由原作业接口按当前权限读取。重判或晚到评语不会改变已发布的统计结果。

```text
GET /api/v1/campus/classes/201/review-metrics/{job_id}/details?kind=points&submission_id=2&version_number=1
```

## 隔离验收

Windows PowerShell 在项目根目录执行。测试在本机创建随机 MySQL 库，复用第二阶段脱敏文件中的一次真实容器运行，其余教学链和运行是测试构造。WSL 计算后验证旧批次、错误发布、最新批次和权限，再释放隔离库。本地保留脱敏快照，可在库释放后复核。不要将测试快照发布到其他库。

```powershell
$env:PYTHONPATH = "$PWD/backend;$PWD"
$sample = '开发相关文档/开发日志/工作记录/evidence/20261230-隔离判题/spark-sample.jsonl'
& .\backend\.venv\Scripts\python.exe -B -X utf8 -m analytics.verify_class_reviews $sample
if ($LASTEXITCODE) { throw "验收失败" }
# 将 <job> 换成输出的隔离批次名，按正式版本主键关联 details.versions
$m = Get-Content "tmp/class-reviews/snapshots/<job>/metrics.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$m.details.transfers | Where-Object knowledge_id -eq 'duplicates'
```

回退前停用新版手动发布。保留快照和新增批次。若已有新对象批次，旧版服务无法直接解读，须保留兼容读取代码或先切换到只读取旧数组批次的版本。不要删除历史记录。
