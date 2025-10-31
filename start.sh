#!/bin/bash

# 口腔医学数据标注系统启动脚本

# 切换到项目目录
cd /home/shenshizhe25/medical_recognition/website

# 使用conda环境web运行gunicorn
# 如果conda未初始化，先初始化
if ! command -v conda &> /dev/null; then
    source /opt/anaconda3/etc/profile.d/conda.sh
fi

# 使用conda run确保在web环境中运行
conda run -n web gunicorn -c gunicorn_config.py wsgi:app

