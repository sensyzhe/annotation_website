#!/bin/bash
# Nginx配置脚本 - 为医学标注系统配置Nginx反向代理

echo "=========================================="
echo "医学标注系统 - Nginx配置脚本"
echo "=========================================="
echo ""

# 检查是否有sudo权限
if ! sudo -n true 2>/dev/null; then
    echo "⚠️  此脚本需要sudo权限，请输入密码："
fi

# 配置文件路径
SOURCE_CONF="/home/shenshizhe25/medical_recognition/website/nginx_site.conf"
TARGET_CONF="/etc/nginx/sites-available/medical_annotation"
ENABLED_CONF="/etc/nginx/sites-enabled/medical_annotation"

echo "步骤 1/5: 复制配置文件..."
sudo cp "$SOURCE_CONF" "$TARGET_CONF"
if [ $? -eq 0 ]; then
    echo "✅ 配置文件已复制"
else
    echo "❌ 复制配置文件失败"
    exit 1
fi

echo ""
echo "步骤 2/5: 启用站点配置..."
sudo ln -sf "$TARGET_CONF" "$ENABLED_CONF"
if [ $? -eq 0 ]; then
    echo "✅ 站点配置已启用"
else
    echo "❌ 启用站点配置失败"
    exit 1
fi

echo ""
echo "步骤 3/5: 测试Nginx配置..."
sudo nginx -t
if [ $? -eq 0 ]; then
    echo "✅ Nginx配置测试通过"
else
    echo "❌ Nginx配置测试失败，请检查配置文件"
    exit 1
fi

echo ""
echo "步骤 4/5: 重新加载Nginx..."
sudo systemctl reload nginx
if [ $? -eq 0 ]; then
    echo "✅ Nginx已重新加载"
else
    echo "❌ 重新加载Nginx失败"
    exit 1
fi

echo ""
echo "步骤 5/5: 验证服务..."
sleep 2

# 检查端口5000是否在监听
if ss -tlnp 2>/dev/null | grep -q ":5000"; then
    echo "✅ 端口5000正在监听"
else
    echo "⚠️  端口5000未监听，请检查配置"
fi

echo ""
echo "=========================================="
echo "配置完成！"
echo "=========================================="
echo ""
echo "📋 服务信息："
echo "   - 外部访问地址: http://166.111.86.31:5000"
echo "   - Nginx监听端口: 5000"
echo "   - Gunicorn地址: 127.0.0.1:8000"
echo ""
echo "🔍 测试命令："
echo "   curl -I http://166.111.86.31:5000/"
echo ""
echo "📝 查看日志："
echo "   tail -f /home/shenshizhe25/medical_recognition/website/logs/nginx_access.log"
echo "   tail -f /home/shenshizhe25/medical_recognition/website/logs/nginx_error.log"
echo ""










