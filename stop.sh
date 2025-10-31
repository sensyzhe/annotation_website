#!/bin/bash

# 口腔医学数据标注系统停止脚本

cd "$(dirname "$0")"

# 读取PID文件
PID_FILE="logs/gunicorn.pid"

echo "🛑 停止医学标注系统..."

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "正在停止主进程 $PID..."
        kill -TERM "$PID" 2>/dev/null
        
        # 等待进程结束
        for i in {1..10}; do
            if ! ps -p "$PID" > /dev/null 2>&1; then
                break
            fi
            sleep 1
        done
        
        # 如果还没结束，强制终止
        if ps -p "$PID" > /dev/null 2>&1; then
            echo "进程未响应，强制终止..."
            kill -9 "$PID" 2>/dev/null
        fi
    else
        echo "PID文件中的进程不存在，清理文件..."
    fi
    rm -f "$PID_FILE"
fi

# 清理所有相关的gunicorn进程
echo "清理所有Gunicorn进程..."
pkill -9 -f "gunicorn.*run:app" 2>/dev/null

# 验证是否停止
sleep 1
if pgrep -f "gunicorn.*run:app" > /dev/null; then
    echo "⚠️  仍有进程在运行，尝试强制终止..."
    pkill -9 -f gunicorn
else
    echo "✅ 所有Gunicorn进程已停止"
fi

# 检查端口
if ss -tlnp 2>/dev/null | grep -q ":5000"; then
    echo "⚠️  端口5000仍被占用"
else
    echo "✅ 端口5000已释放"
fi

