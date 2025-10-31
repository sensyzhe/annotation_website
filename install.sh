#!/bin/bash

echo "========================================="
echo "口腔医学数据标注系统 - 安装脚本"
echo "========================================="

# 检查是否在正确的目录
if [ ! -f "wsgi.py" ]; then
    echo "错误：请在项目根目录运行此脚本"
    exit 1
fi

# 创建虚拟环境（可选）
read -p "是否创建Python虚拟环境？(y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
    source venv/bin/activate
    echo "虚拟环境已创建并激活"
fi

# 安装Python依赖
echo "安装Python依赖..."
pip install -r requirements.txt

# 创建必要的目录
echo "创建必要的目录..."
mkdir -p static/uploads/medical_records
mkdir -p static/uploads/oral_images
mkdir -p logs

# 创建日志目录（系统级）
echo "创建系统日志目录..."
sudo mkdir -p /var/log/gunicorn
sudo chmod 777 /var/log/gunicorn

# 测试运行
read -p "是否测试运行应用？(y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "启动开发服务器..."
    echo "访问 http://localhost:5000"
    echo "按 Ctrl+C 停止"
    python run.py
fi

echo ""
echo "========================================="
echo "安装完成！"
echo "========================================="
echo ""
echo "下一步："
echo "1. 测试运行: python run.py"
echo "2. 生产部署: ./start.sh"
echo "3. 配置Nginx: sudo cp nginx.conf /etc/nginx/sites-available/medical_annotation"
echo "4. 配置系统服务: sudo cp medical-annotation.service /etc/systemd/system/"
echo ""
echo "详细部署说明请查看 DEPLOYMENT.md"
echo ""

