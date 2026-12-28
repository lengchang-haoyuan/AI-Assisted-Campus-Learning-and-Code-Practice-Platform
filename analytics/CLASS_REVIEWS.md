# 从项目库布置作业与查看班级问题分布

## 启用

全新安装使用 `backend/schema.sql`。已有教学、评阅与 Python 实践表的 MySQL 8 开发库请先备份，依次执行一次 [退回标签及批次迁移](../backend/migrations/20261228_class_reviews.sql) 和 [提交代码快照迁移](../backend/migrations/20261228_class_practice.sql)，再重启前后端。旧反馈中的空标签会显示为未分类。题库随代码加载，自定义任务仍可提交文字和仓库链接。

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
wsl.exe -- bash -lc "export SPARK_LOCAL_IP=127.0.0.1; ~/scholarhub-analytics/.venv/bin/python -m analytics.class_reviews compute --job-id $job"
if ($LASTEXITCODE) { throw "计算失败" }
& $python -m analytics.class_reviews publish --job-id $job
```

每班每次使用新批次名。抽取截止时刻之前的提交与退回，包含截止时刻。快照保存在本机 `tmp/class-reviews`，不含代码、姓名和评语正文。反馈明细由后端按当前任教资格读取。原有个人分析独立运行。

每个问题分别按全班、作业、作业版本去重统计学生。多选可同时计入不同问题，不能把各类人数相加。连续两版按同一份作业相邻两次退回中共有的标签统计，以后一版归组，组内按作业提交去重。未分类不推断连续问题。重交耗时从退回到下一版提交，未重交单列且不计入中位数。
