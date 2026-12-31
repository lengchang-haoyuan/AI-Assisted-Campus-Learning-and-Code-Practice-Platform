"""由 Ubuntu 进程通过 WSL 互操作启动。仅使用 Windows 本机的受限 MySQL 连接。"""

import json
import os
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.database import create_database_engine
from app.repositories.judge import JudgeRepository


def serve():
    config = Path(__file__).resolve().parents[1] / ".env"
    url = os.getenv("JUDGE_DATABASE_URL") or dotenv_values(config).get("JUDGE_DATABASE_URL")
    if not url or make_url(url).host not in ("localhost", "127.0.0.1"):
        raise ValueError("需要本机判题账号")
    engine = create_database_engine(url)
    with engine.connect() as connection, Session(connection) as db:
        repository = JudgeRepository(db)
        with db.begin():
            locked = db.scalar(text("SELECT GET_LOCK(CONCAT('judge:', DATABASE()), 0)"))
            if not locked:
                raise RuntimeError("已有判题进程")
            repository.recover()
        print("ready", flush=True)
        for line in sys.stdin:
            if line.strip() != "claim":
                raise ValueError("未知操作")
            with db.begin():
                job = repository.claim()
            print(json.dumps(job), flush=True)
            if not job:
                continue
            reply = sys.stdin.readline()
            if not reply:
                break
            with db.begin():
                run = repository.finish(job["run_id"], **json.loads(reply))
                status = run.exit_type
            print(status, flush=True)


if __name__ == "__main__":
    try:
        serve()
    except Exception:
        sys.exit("判题数据库连接或写入失败，请检查本机专用账号、迁移及独占锁。")
