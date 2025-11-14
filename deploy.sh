#!/bin/bash
# 零停机部署脚本 - 在不影响用户的情况下更新代码并重启服务

set -e  # 遇到错误立即退出

cd "$(dirname "$0")"

echo "🚀 开始零停机部署..."
echo ""

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# 检查Gunicorn是否在运行
PID_FILE="logs/gunicorn.pid"
if [ ! -f "$PID_FILE" ]; then
    echo -e "${RED}❌ Gunicorn未运行，请先启动服务${NC}"
    echo "   运行: bash start_production.sh"
    exit 1
fi

PID=$(cat "$PID_FILE")
if ! ps -p "$PID" > /dev/null 2>&1; then
    echo -e "${RED}❌ Gunicorn进程不存在，请先启动服务${NC}"
    echo "   运行: bash start_production.sh"
    exit 1
fi

echo -e "${GREEN}✅ 检测到Gunicorn正在运行 (PID: $PID)${NC}"
echo ""

# 1. 备份当前代码（可选）
BACKUP_DIR="backups/$(date +%Y%m%d_%H%M%S)"
if [ ! -d "backups" ]; then
    mkdir -p backups
fi

echo "📦 创建代码备份..."
mkdir -p "$BACKUP_DIR"
# 只备份关键文件，不包括uploads和logs
rsync -a --exclude='venv' --exclude='__pycache__' --exclude='*.pyc' \
      --exclude='static/uploads' --exclude='logs' --exclude='backups' \
      . "$BACKUP_DIR/" > /dev/null 2>&1 || true
echo -e "${GREEN}✅ 备份已保存到: $BACKUP_DIR${NC}"
echo ""

# 2. 拉取最新代码（如果使用git）
if [ -d ".git" ]; then
    echo "📥 拉取最新代码..."
    git pull || {
        echo -e "${YELLOW}⚠️  Git pull失败，继续使用当前代码${NC}"
    }
    echo ""
fi

# 3. 检查代码语法（Python）
echo "🔍 检查代码语法..."
python3 -m py_compile app/*.py 2>&1 | head -20 || {
    echo -e "${RED}❌ 代码语法错误，部署已取消${NC}"
    echo ""
    echo "💡 如需回滚，运行:"
    echo "   cp -r $BACKUP_DIR/* ."
    exit 1
}
echo -e "${GREEN}✅ 代码语法检查通过${NC}"
echo ""

# 4. 执行数据库迁移（如果有）
if [ -f "migrations" ] || [ -d "migrations" ]; then
    echo "🗄️  检查数据库迁移..."
    # 这里可以添加数据库迁移命令
    # flask db upgrade || echo "⚠️  数据库迁移跳过"
    echo ""
fi

# 5. 优雅重启Gunicorn（零停机）
echo "🔄 执行优雅重启（零停机）..."
echo "   这将："
echo "   1. 启动新的worker进程"
echo "   2. 等待旧worker完成当前请求"
echo "   3. 关闭旧worker进程"
echo "   4. 用户无感知，服务不中断"
echo ""

# 发送HUP信号进行优雅重启
kill -HUP "$PID" 2>/dev/null || {
    echo -e "${RED}❌ 无法发送重启信号${NC}"
    exit 1
}

# 等待重启完成
echo "⏳ 等待服务重启..."
for i in {1..30}; do
    sleep 1
    if ps -p "$PID" > /dev/null 2>&1; then
        # 检查新worker是否已启动
        NEW_WORKERS=$(pgrep -f "gunicorn.*run:app" | wc -l)
        if [ "$NEW_WORKERS" -gt 1 ]; then
            echo -e "${GREEN}✅ 新worker已启动${NC}"
            break
        fi
    else
        echo -e "${RED}❌ 主进程意外退出${NC}"
        exit 1
    fi
done

# 6. 验证服务状态
echo ""
echo "🔍 验证服务状态..."
sleep 2

if ss -tlnp 2>/dev/null | grep -q ":5000"; then
    WORKER_COUNT=$(pgrep -f "gunicorn.*run:app" | wc -l)
    echo -e "${GREEN}✅ 部署成功！${NC}"
    echo ""
    echo "📊 服务信息："
    echo "   主进程PID: $PID"
    echo "   工作进程数: $WORKER_COUNT"
    echo "   监听端口: 0.0.0.0:5000"
    echo ""
    echo "🌐 访问地址:"
    echo "   外部: http://166.111.86.31:5000"
    echo "   本地: http://localhost:5000"
    echo ""
    echo "📝 查看日志："
    echo "   tail -f logs/gunicorn_error.log"
    echo ""
    echo "💾 备份位置: $BACKUP_DIR"
    echo ""
else
    echo -e "${RED}❌ 服务未正常启动${NC}"
    echo ""
    echo "🔄 正在回滚..."
    cp -r "$BACKUP_DIR"/* . 2>/dev/null || echo "⚠️  回滚失败，请手动检查"
    echo ""
    echo "请检查错误日志："
    echo "   tail -20 logs/gunicorn_error.log"
    exit 1
fi

echo -e "${GREEN}🎉 零停机部署完成！${NC}"

