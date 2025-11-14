#!/bin/bash
# 快速零停机部署脚本（简化版）

cd "$(dirname "$0")"

PID_FILE="logs/gunicorn.pid"

# 检查服务是否运行
if [ ! -f "$PID_FILE" ] || ! ps -p $(cat "$PID_FILE") > /dev/null 2>&1; then
    echo "❌ Gunicorn未运行，请先启动: bash start_production.sh"
    exit 1
fi

echo "🔄 执行零停机重启..."
PID=$(cat "$PID_FILE")
kill -HUP "$PID"

echo "⏳ 等待重启完成..."
sleep 3

if ss -tlnp 2>/dev/null | grep -q ":5000"; then
    echo "✅ 部署完成！服务正常运行"
else
    echo "❌ 部署失败，请检查日志: tail -20 logs/gunicorn_error.log"
    exit 1
fi

