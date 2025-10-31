# 生产环境部署指南

## ⚠️ 警告信息说明

```
WARNING: This is a development server. Do not use it in a production deployment.
```

这是Flask开发服务器的警告，意思是：
- 当前使用的是 **开发服务器**（`python run.py`）
- **不适合** 用于生产环境（对外提供服务）
- 应该使用 **生产级WSGI服务器**（如Gunicorn）

## 📊 开发环境 vs 生产环境

| 特性 | 开发环境 (python run.py) | 生产环境 (Gunicorn + Nginx) |
|------|------------------------|---------------------------|
| **性能** | 低（单进程） | 高（多进程/多线程） |
| **并发处理** | 差（1-2个请求） | 强（100+请求） |
| **稳定性** | 容易崩溃 | 稳定可靠 |
| **自动重启** | 无 | 有 |
| **负载均衡** | 无 | 有 |
| **静态文件** | Flask处理（慢） | Nginx直接处理（快） |
| **适用场景** | 开发、测试、调试 | 生产、对外服务 |

## 🚀 快速切换

### 方式1：继续使用开发环境（当前）

**优点**：简单方便，适合开发测试  
**缺点**：性能低，有警告

```bash
# 启动开发服务器
cd /home/shenshizhe25/medical_recognition/website
./start_dev.sh

# 或直接运行
python run.py
```

**访问地址**：http://166.111.86.31:5000

### 方式2：切换到生产环境（推荐）

**优点**：高性能，无警告，适合正式使用  
**缺点**：需要配置Nginx

#### Step 1: 安装Gunicorn（如果还没安装）

```bash
pip install gunicorn
```

#### Step 2: 启动Gunicorn

```bash
cd /home/shenshizhe25/medical_recognition/website
./start_production.sh
```

这将：
- 停止开发服务器（端口5000）
- 启动Gunicorn（端口8000，内部访问）
- 显示运行状态

#### Step 3: 配置Nginx（可选但推荐）

**如果有Nginx**：

```bash
# 复制配置文件
sudo cp nginx_site.conf /etc/nginx/sites-available/medical_annotation

# 创建软链接
sudo ln -s /etc/nginx/sites-available/medical_annotation /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重启Nginx
sudo systemctl restart nginx
```

**如果没有Nginx**：

可以直接访问 Gunicorn：
```bash
# 修改 gunicorn_config.py
bind = "0.0.0.0:5000"  # 改为监听所有接口
```

然后重启：
```bash
./start_production.sh
```

## 📋 当前已创建的文件

```
medical_recognition/website/
├── gunicorn_config.py      # Gunicorn配置
├── nginx_site.conf         # Nginx配置（示例）
├── start_production.sh     # 生产环境启动脚本
├── start_dev.sh           # 开发环境启动脚本
└── logs/                  # 日志目录
    ├── gunicorn_access.log
    ├── gunicorn_error.log
    └── gunicorn.pid
```

## 🔍 查看运行状态

### 开发环境

```bash
# 查看进程
ps aux | grep "python run.py"

# 查看端口
lsof -i:5000

# 查看日志
tail -f app.log
```

### 生产环境

```bash
# 查看Gunicorn进程
ps aux | grep gunicorn

# 查看端口
lsof -i:8000

# 查看日志
tail -f logs/gunicorn_access.log
tail -f logs/gunicorn_error.log

# 查看工作进程数
ps aux | grep gunicorn | grep -v grep | wc -l
```

## 🛑 停止服务

### 开发环境

```bash
lsof -ti:5000 | xargs kill -9
```

### 生产环境

```bash
# 方式1：通过PID文件
kill $(cat logs/gunicorn.pid)

# 方式2：杀死所有gunicorn进程
pkill -f gunicorn
```

## 🎯 性能对比

### 开发服务器
- 进程数：1
- 线程数：1
- 并发请求：1-2个
- 响应时间：较慢
- CPU使用：单核

### 生产服务器（Gunicorn）
- 进程数：CPU核心数 * 2 + 1（自动）
- 线程数：每进程2个
- 并发请求：100+个
- 响应时间：快
- CPU使用：多核并行

## 💡 建议

### 开发阶段（现在可以继续用）
```bash
python run.py
```
- ✅ 自动重载代码
- ✅ 详细的错误信息
- ✅ 调试方便

### 正式使用/对外服务
```bash
./start_production.sh
```
- ✅ 高性能
- ✅ 稳定可靠
- ✅ 无警告信息

## 📝 配置说明

### Gunicorn配置（gunicorn_config.py）

```python
bind = "127.0.0.1:8000"       # 绑定地址
workers = CPU核心数 * 2 + 1    # 工作进程数
threads = 2                   # 每进程线程数
timeout = 120                 # 超时时间
max_requests = 1000           # 最大请求数后重启
```

### Nginx配置（nginx_site.conf）

```nginx
listen 5000;                  # 监听端口
client_max_body_size 200M;    # 上传限制
proxy_pass http://127.0.0.1:8000;  # 代理到Gunicorn
```

## 🔄 切换流程

### 从开发切换到生产

```bash
# 1. 停止开发服务器
lsof -ti:5000 | xargs kill -9

# 2. 启动生产服务器
./start_production.sh

# 3. 配置Nginx（可选）
sudo cp nginx_site.conf /etc/nginx/sites-available/medical_annotation
sudo ln -s /etc/nginx/sites-available/medical_annotation /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 从生产切换回开发

```bash
# 1. 停止生产服务器
kill $(cat logs/gunicorn.pid)

# 2. 启动开发服务器
./start_dev.sh
```

## ❓ 常见问题

### Q: 现在必须切换到生产环境吗？
**A**: 不必须。如果只是开发测试，可以继续用开发服务器。警告只是提示，不影响功能。

### Q: 切换到生产环境会影响功能吗？
**A**: 不会。所有功能都一样，只是性能更好、更稳定。

### Q: 没有Nginx可以用Gunicorn吗？
**A**: 可以。修改 `gunicorn_config.py` 中的 `bind = "0.0.0.0:5000"` 即可直接访问。

### Q: 如何知道当前用的是哪种环境？
**A**: 查看进程：
```bash
# 开发环境
ps aux | grep "python run.py"

# 生产环境
ps aux | grep gunicorn
```

## 🎓 总结

**警告信息的意思**：
- 当前使用开发服务器
- 建议生产环境使用Gunicorn

**你的选择**：
1. **继续开发测试** → 忽略警告，继续用 `python run.py`
2. **正式对外服务** → 使用 `./start_production.sh` 切换到生产环境

**推荐**：
- 开发阶段：开发服务器（方便调试）
- 测试阶段：生产服务器（测试性能）
- 正式使用：生产服务器 + Nginx（最佳实践）

## 更新时间
2025-10-22
