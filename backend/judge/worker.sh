#!/bin/sh
# 只管理当前用户在本项目启动的判题进程。
set -eu
cd "$(dirname "$0")/.."
umask 077
dir="$HOME/.local/state/scholarhub-judge"
mkdir -p "$dir"
pidfile="$dir/worker.pid"
running() {
    [ -s "$pidfile" ] || return 1
    pid=$(cat "$pidfile")
    case "$pid" in *[!0-9]*|'') return 1;; esac
    [ "$(readlink "/proc/$pid/cwd")" = "$PWD" ] &&
        [ "$(tr '\0' ' ' < "/proc/$pid/cmdline")" = "python3 -u -m judge.worker " ]
}
case "${1:-}" in
    start)
        if running; then echo "已运行 PID $pid"; exit 0; fi
        nohup python3 -u -m judge.worker </dev/null >>"$dir/worker.log" 2>&1 &
        echo "$!" > "$pidfile"
        sleep 2
        if running; then echo "已启动 PID $pid"; else tail -n 3 "$dir/worker.log"; exit 1; fi
        ;;
    stop)
        if running; then
            kill -TERM "$pid"
            while running; do sleep 1; done
        fi
        echo "已停止"
        ;;
    status)
        if running; then echo "运行中 PID $pid"; else echo "未运行"; fi
        docker image inspect --format '{{.RepoTags}}' scholarhub-python:3.12.12 scholarhub-java:21.0.9-10
        if [ -f "$dir/worker.log" ]; then tail -n 5 "$dir/worker.log"; fi
        ;;
    *) echo "用法: sh judge/worker.sh start|stop|status"; exit 2;;
esac
