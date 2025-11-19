#!/bin/bash
# 生产环境启动脚本

cd "$(dirname "$0")"

echo "🚀 启动医学标注系统..."

# 停止已有的进程
echo "检查并停止已有服务..."
bash stop.sh > /dev/null 2>&1

# 创建必要的目录
mkdir -p logs
mkdir -p static/uploads/medical_records
mkdir -p static/uploads/oral_images

# 启动Gunicorn（使用openmmlab环境）
echo "启动Gunicorn（openmmlab环境）..."
source /opt/anaconda3/etc/profile.d/conda.sh
conda run -n openmmlab gunicorn -c gunicorn_config.py run:app --daemon

# 等待服务启动
echo "等待服务启动..."
for i in {1..15}; do
    if ss -tlnp 2>/dev/null | grep -q ":5000"; then
        break
    fi
    sleep 1
done

# 验证启动状态
if ss -tlnp 2>/dev/null | grep -q ":5000"; then
    WORKER_COUNT=$(pgrep -f "gunicorn.*run:app" | wc -l)
    echo ""
    echo "✅ Gunicorn已成功启动"
    echo "   监听端口: 0.0.0.0:5000"
    echo "   工作进程数: $WORKER_COUNT"
    echo "   PID文件: logs/gunicorn.pid"
    echo ""
    echo "📋 服务信息："
    echo "   外部访问: http://166.111.86.31:5000"
    echo "   本地访问: http://localhost:5000"
    echo ""
    echo "📝 查看日志："
    echo "   访问日志: tail -f logs/gunicorn_access.log"
    echo "   错误日志: tail -f logs/gunicorn_error.log"
    echo ""
    echo "🛑 停止服务："
    echo "   bash stop.sh"
    echo ""
else
    echo ""
    echo "❌ Gunicorn启动失败"
    echo ""
    echo "请检查错误日志："
    echo "   tail -20 logs/gunicorn_error.log"
    echo ""
    exit 1
fi
