#!/bin/bash
# 启动医疗病历标注系统

# 进入项目目录
cd /home/shenshizhe25/medical_recognition/website

# 激活conda环境（使用openmmlab环境）
source /opt/anaconda3/etc/profile.d/conda.sh
conda activate openmmlab

# 启动Gunicorn
gunicorn -c gunicorn_config.py wsgi:app

