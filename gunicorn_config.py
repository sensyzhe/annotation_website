# Gunicorn 配置文件
import multiprocessing

# 绑定地址
bind = "0.0.0.0:5000"

# 工作进程数（限制最大为4，避免资源耗尽）
cpu_count = multiprocessing.cpu_count()
workers = min(4, cpu_count * 2 + 1)  # 最多4个worker

# 工作模式（sync, gevent, eventlet等）
worker_class = "sync"

# 每个worker的线程数
threads = 2

# 超时时间（秒）- 处理多张图片上传
timeout = 300  # 5分钟，足够处理多张图片上传

# 最大请求数，超过后重启worker（防止内存泄漏）
max_requests = 1000
max_requests_jitter = 50

# 日志
accesslog = "/home/shenshizhe25/medical_recognition/website/logs/gunicorn_access.log"
errorlog = "/home/shenshizhe25/medical_recognition/website/logs/gunicorn_error.log"
loglevel = "info"

# 确保print输出到错误日志
import sys
sys.stdout = sys.stderr  # 将stdout重定向到stderr，这样print会输出到errorlog

# 进程名称
proc_name = "medical_annotation"

# 守护进程
daemon = False

# PID文件
pidfile = "/home/shenshizhe25/medical_recognition/website/logs/gunicorn.pid"
