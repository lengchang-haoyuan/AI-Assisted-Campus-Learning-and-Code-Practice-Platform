# ScholarHub 第 2 阶段 · 单机隔离判题

部署目标是答辩电脑。Windows 运行 FastAPI、MySQL 和 Vue，Ubuntu 24.04（WSL 2）顺序处理判题，原 Spark 环境不变。容器限制适用于本机演示，未做公网多租户安全认证。

## 1. 准备镜像

**Windows PowerShell，在项目根目录运行**。演示环境使用 Docker Desktop 的 Ubuntu 集成，无需在 Ubuntu 再装 Docker Engine。请先启动 Docker Desktop 并等待引擎就绪。新机器参考 [Windows 安装说明](https://docs.docker.com/desktop/setup/install/windows-install/) 和 [WSL 2 集成](https://docs.docker.com/desktop/features/wsl/)，在 Settings → Resources → WSL Integration 中选中 Ubuntu-24.04。

```powershell
wsl.exe --list --verbose
wsl.exe -d Ubuntu-24.04 -- docker version
wsl.exe -d Ubuntu-24.04
```

**Ubuntu，在项目的 backend 目录运行**。从上述 PowerShell 进入时当前目录是项目根目录。另开 Ubuntu 窗口时，先进入实际的仓库根目录。

```bash
cd backend
docker version
docker pull python:3.12.12-slim-bookworm
docker pull eclipse-temurin:21.0.9_10-jdk-jammy
sh judge/build.sh
docker image inspect --format '{{.RepoTags}}' scholarhub-python:3.12.12 scholarhub-java:21.0.9-10
```

仅首次准备或更换镜像时需要拉取和构建。构建上下文分别为 `judge/images/python` 和 `judge/images/java`，只包含入口和 Dockerfile。构建阶段不需要访问项目源码、题库或数据库。答辩前完成以上准备，日常启动直接进入第 3 步。若从 Windows 检出时 shell 文件被转换为 CRLF，先将三个 .sh 文件保存为 LF，其中包括 Java 镜像内的 run.sh，再构建。

## 2. Windows 数据库与开关

判题开关默认关闭，首次部署保留 `JUDGE_ENABLED=false`。关闭时不再登记新任务，Web 仍会读取已交代码版本的已有判题。升级前需完成下述判题表迁移。需要复现整个隔离流程时直接用第 4 步。

**Windows PowerShell，项目根目录**。以下命令只读验证现有本机连接。实测 Ubuntu 直连 127.0.0.1 的 3306 被拒绝，WSL 网关返回 MySQL 1130。通过 WSL 互操作启动 Windows 虚拟环境的数据库子进程已实测成功。未增加监听端口、远程授权或防火墙规则。

```powershell
Set-Location backend
wsl.exe -d Ubuntu-24.04 -- .venv/Scripts/python.exe -c "from app.core.database import check_database_connection; print(bool(check_database_connection()))"
```

**只在获准接入的目标库执行以下准备**。已有班级作业快照的库依次应用 `backend/migrations/20261229_judge_runs.sql` 和 `backend/migrations/20261229_judge_worker.sql`。已完成第一份时只执行第二份。新装使用 `backend/schema.sql`，其中建库和 USE 默认目标为 scholarhub，隔离环境必须改用独立库名。不要重复执行增量。在仓库根目录打开 MySQL 客户端并选定已授权的目标库后，按实际路径使用 `SOURCE`，示例如下。

```sql
SELECT DATABASE();
SOURCE backend/migrations/20261229_judge_runs.sql
SOURCE backend/migrations/20261229_judge_worker.sql
SHOW COLUMNS FROM judge_runs;
```

给本机专用账号的权限示例如下，替换库名和账号名。仅由数据库管理员在授权后配置。该账号不需要读用户表、练习草稿或教师反馈。参考 [MySQL GRANT](https://dev.mysql.com/doc/refman/8.0/en/grant.html)。

```sql
GRANT SELECT (id, practice_snapshot) ON target_db.submission_versions TO 'judge_user'@'localhost';
GRANT SELECT, UPDATE ON target_db.judge_runs TO 'judge_user'@'localhost';
GRANT INSERT ON target_db.judge_case_results TO 'judge_user'@'localhost';
```

对照 [无凭据配置示例](config.env.example)，在 Windows 本机 `backend/.env` 追加两项即可，无需覆盖原文件。业务 `DATABASE_URL` 和受限 `JUDGE_DATABASE_URL` 必须指向同一获准库，建议主机写 127.0.0.1，密码中的保留字符做 URL 编码。不得使用管理员连接代替判题账号。先确认两份迁移就绪再将 `JUDGE_ENABLED` 设为 true，重启本项目 FastAPI 让设置生效。一键启动可能复用已有进程。不要把密码写到命令行、项目文件、日志或 Docker 配置。

## 3. 日常启停和排障

**Windows PowerShell，项目根目录**。原启动器不安装 Docker、不构建镜像、不自动启动判题进程。仅网页演示可以加 `-SkipWsl`，原启动方式不变。

```powershell
.\一键启动.cmd -SkipWsl -NoBrowser
```

**Ubuntu，项目 backend 目录**。启动、查看和停止是三个独立操作，正常使用只执行前两行。WSL 互操作须可用。

```bash
sh judge/worker.sh start
sh judge/worker.sh status
sh judge/worker.sh stop
```

入口为 `python3 -m judge.worker`，前台加 `--once` 最多处理一个任务。不要与后台实例一起启动。日志在 `~/.local/state/scholarhub-judge/worker.log`，只含任务号、状态或通用错误。Ubuntu 进程管理容器并比较输出，Windows 子进程 `judge.bridge` 通过管道读写本地库，持有数据库独占消费锁。没有额外常驻 API。

- 看不到 Docker Server 时检查 Docker Desktop 和 Ubuntu 集成。找不到镜像时回第 1 步。镜像未就绪时不领取新任务，进程每 5 秒检查一次，已有正式提交和教师评阅保留。
- 数据库连接失败时检查 `JUDGE_DATABASE_URL`、本机账号授权、两张表版本及是否已有进程。不要开放 MySQL 或 Docker TCP 端口。
- 进程执行中断或引擎中途退出时，恢复引擎后启动进程。新进程取得锁后恢复遗留的 running 任务，最多重新领取一次。再次中断则标记平台异常，原作业保留。正常判题完成后同一任务不可覆盖。授权重判由业务端在事务中调用 `JudgeRepository(db).register(version_id, rejudge_key=新请求标识)`，使用同一正式版本，保留历史。
- 若网页未显示判题，检查开关、后端是否重启、是否为已适配的五题及是否确认交作业。旧作业不补判。进入“版本与反馈”，等待期间可点击“刷新判题状态”。原 Python 浏览器自测、学生声明、正式判题、教师评阅分别记录。
- 回退时先停止进程，关闭开关并重启 Web。保留两表、快照、历史测试集及正式版本，旧版 Web 仍可读取原有数据。不清理其他容器或镜像。

## 4. 最小验收和取数

**Ubuntu，项目 backend 目录**。先用不依赖题库的小程序检查两个镜像，再跑五题。只限制本次容器网络，无需关闭整机网络。

```bash
python3 - <<'PY'
from judge.sandbox import execute
from judge.protocol import case_input
assert execute('python', case_input('echo', [2]) + b'\ndef echo(x): return x+1')[:2] == ('ok', b'3\n')
kind, jar, _ = execute('java', b'public class Solution { public static boolean leap(int n){return n==2;} }', compile_java=True)
assert kind == 'ok'
assert execute('java', case_input('Solution.leap', [2]) + jar)[:2] == ('ok', b'true\n')
print('OK')
PY
python3 -m tests.verify_judge_images
```

只复测指定题可加 `py-mask` 等题号，只测资源边界加 `limits`。每个测试点新建无挂载的容器，固定 UID/GID 65534、1 CPU、384 MiB、64 进程、只读根目录、32 MiB 临时空间、关闭网络、丢弃全部 capabilities、禁止提权，保留默认 seccomp，执行阶段 `--pull=never`。Java 在独立容器中以 `-proc:none` 编译一次，仅传递受限大小的 JAR，各点独立运行。编译限 12 秒、单点限 4 秒，标准输出和错误流各限 16 KiB，JAR 限 512 KiB。正常退出、超时和异常清理本次容器，重启后仅清理带本项目标签的遗留项。参考 [Docker 网络隔离](https://docs.docker.com/engine/network/drivers/none/) 和 [默认系统调用过滤](https://docs.docker.com/engine/security/seccomp/)。

**Windows PowerShell，项目 backend 目录**。以下是隔离验收，要求本机现有连接有新建隔离库及临时用户的权限。只在测试期间创建随机库和临时最小权限账号，结束后释放。测试用合成师生数据，正式业务开关可保持关闭。运行时不要并行执行另一个判题实例。

```powershell
$env:VERIFY_JUDGE_WORKER = '1'
try { .\.venv\Scripts\python.exe -m tests.verify_judge_mysql }
finally { Remove-Item Env:VERIFY_JUDGE_WORKER }
```

| 数据位置 | 对应关系 |
|---|---|
| 练习与交版 | 学生选定练习尝试后，原提交事务从 `practice_snapshot` 绑定语言、代码和题目版本，并创建 pending 任务。自定义作业与其余题不登记 |
| 正式版本响应 | `GET /api/v1/campus/submissions/{submission_id}/versions` 的 `items[].judge` 来自该版本最新登记的运行。只显示汇总、简短诊断、公开失败点和公开测试点状态 public_results。completed_at 和 test_set_version 用于区分判题时间及可比范围 |
| 时间与退出类型 | `queue_ms` 为登记至本次领取的间隔，恢复时含此前等待和中断间隔。`compile_ms` 为编译阶段耗时，`elapsed_ms` 为本次各点执行墙钟时间之和，包含容器启动与通信。退出类型为 `exit_type` |
| 统计 | 按 `submission_version_id` 取截止时间前最后一条 completed，按 `completed_at DESC, id DESC` 选一条，再关联 `judge_case_results.run_id`。编译失败无逐点记录，平台异常不计分。隐藏点仅在可信侧比较，分析只用标签和结构化结果 |

[网页版本对照](../../docs/screenshots/versions.png) 展示一次演示班重交。另一次独立的隔离判题记录见 [Spark JSON Lines](../../开发相关文档/开发日志/工作记录/evidence/20261230-隔离判题/spark-sample.jsonl)。匿名键只在该样本内关联，`points` 按测试点展开。样本不含代码、评语、输入、预期或实际返回值。班级计算和样本复核见 [Spark 指标字典](../../analytics/CLASS_REVIEWS.md)。
