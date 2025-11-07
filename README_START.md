# 启动应用指南

## 方法一：使用启动脚本（推荐）

```bash
cd /home/shenshizhe25/medical_recognition/website
./start.sh
```

## 方法二：手动启动

```bash
# 1. 进入项目目录
cd /home/shenshizhe25/medical_recognition/website

# 2. 激活conda环境
source /opt/anaconda3/etc/profile.d/conda.sh
conda activate web

# 3. 启动应用
gunicorn -c gunicorn_config.py wsgi:app
```

## 方法三：后台运行

```bash
# 后台运行（不阻塞终端）
nohup bash -c "source /opt/anaconda3/etc/profile.d/conda.sh && conda run -n web gunicorn -c gunicorn_config.py wsgi:app" > /dev/null 2>&1 &
```

## 方法四：使用conda run（推荐）

```bash
cd /home/shenshizhe25/medical_recognition/website
conda run -n web gunicorn -c gunicorn_config.py wsgi:app
```

## 停止应用

```bash
# 查找进程
ps aux | grep "gunicorn.*wsgi"

# 停止进程
pkill -f "gunicorn.*wsgi"
```

## 查看日志

```bash
# 查看错误日志
tail -f logs/gunicorn_error.log

# 查看访问日志
tail -f logs/gunicorn_access.log

# 查看大模型处理日志
tail -f logs/gunicorn_error.log | grep -E "(大模型|LLM|自动填充)"
```

## 配置说明

应用配置在 `.env` 文件中，包括：
- `LLM_PROVIDER`: 大模型提供商（openai/claude/qwen/wenxin）
- `LLM_API_KEY`: 大模型API密钥
- `LLM_MODEL`: 模型名称（可选）
- `LLM_BASE_URL`: API基础URL（可选）

## 访问地址

应用启动后，访问：http://localhost:5000/annotation/

