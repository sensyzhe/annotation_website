#!/bin/bash
# 快速回滚脚本

cd "$(dirname "$0")"

echo "🔄 查找最近的备份..."
BACKUP_DIR=$(ls -td backups/*/ 2>/dev/null | head -1)

if [ -z "$BACKUP_DIR" ]; then
    echo "❌ 未找到备份目录"
    exit 1
fi

echo "📦 找到备份: $BACKUP_DIR"
echo "⚠️  确认要回滚到此备份吗？(y/N)"
read -r confirm

if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
    echo "❌ 回滚已取消"
    exit 0
fi

echo "🔄 正在回滚..."
rsync -a --exclude='venv' --exclude='__pycache__' --exclude='*.pyc' \
      --exclude='static/uploads' --exclude='logs' --exclude='backups' \
      "$BACKUP_DIR" . || {
    echo "❌ 回滚失败"
    exit 1
}

echo "🔄 重启服务..."
PID_FILE="logs/gunicorn.pid"
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    kill -HUP "$PID" 2>/dev/null || bash start_production.sh
else
    bash start_production.sh
fi

echo "✅ 回滚完成！"

