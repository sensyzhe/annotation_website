#!/bin/bash
# 开发环境启动脚本（当前使用的）

echo "🔧 启动开发服务器..."

# 停止现有服务
lsof -ti:5000 | xargs kill -9 2>/dev/null
lsof -ti:8000 | xargs kill -9 2>/dev/null

cd /home/shenshizhe25/medical_recognition/website
nohup python run.py > app.log 2>&1 &

sleep 3

if lsof -i:5000 > /dev/null; then
    echo "✅ 开发服务器已启动"
    echo "   访问地址: http://166.111.86.31:5000"
    echo "   查看日志: tail -f app.log"
else
    echo "❌ 启动失败"
fi
