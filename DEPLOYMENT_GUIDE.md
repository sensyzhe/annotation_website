# 零停机部署指南

## 🎯 目标
在不影响用户使用的情况下修复bug并上线新版本。

## 🚀 快速部署

### 方式1：使用部署脚本（推荐）

```bash
cd /home/shenshizhe25/medical_recognition/website
bash deploy.sh
```

这个脚本会：
1. ✅ 自动备份当前代码
2. ✅ 拉取最新代码（如果使用git）
3. ✅ 检查代码语法
4. ✅ **零停机重启**（使用Gunicorn优雅重启）
5. ✅ 验证服务状态
6. ✅ 如果失败自动回滚

### 方式2：手动部署

#### Step 1: 备份代码
```bash
cd /home/shenshizhe25/medical_recognition/website
cp -r app backups/app_$(date +%Y%m%d_%H%M%S)
```

#### Step 2: 更新代码
```bash
# 如果使用git
git pull

# 或者手动替换文件
# 编辑你的代码文件...
```

#### Step 3: 检查语法
```bash
python3 -m py_compile app/*.py
```

#### Step 4: 零停机重启
```bash
# 获取Gunicorn主进程PID
PID=$(cat logs/gunicorn.pid)

# 发送HUP信号进行优雅重启
kill -HUP $PID
```

#### Step 5: 验证
```bash
# 检查服务是否正常
ss -tlnp | grep :5000

# 查看日志
tail -f logs/gunicorn_error.log
```

## 🔄 零停机重启原理

### Gunicorn优雅重启（Graceful Reload）

当发送 `HUP` 信号给Gunicorn主进程时：

1. **主进程**接收到信号
2. **启动新的worker进程**（加载新代码）
3. **新worker开始处理新请求**
4. **等待旧worker完成当前请求**
5. **关闭旧worker进程**
6. **用户无感知，服务不中断**

### 时间线示例

```
时间    操作
----    ----
T0      发送HUP信号
T1      新worker启动（加载新代码）
T2      新请求 → 新worker处理
T3      旧请求 → 旧worker继续处理
T4      旧worker完成，关闭
T5      所有请求由新worker处理
```

整个过程通常只需要 **2-5秒**，用户几乎感觉不到。

## 📋 部署前检查清单

- [ ] 代码已测试通过
- [ ] 数据库迁移（如有）已准备
- [ ] 备份已创建
- [ ] 服务正在运行（`ps aux | grep gunicorn`）
- [ ] 端口5000正常监听（`ss -tlnp | grep :5000`）

## ⚠️ 注意事项

### 1. 数据库迁移
如果修改了数据库模型，需要先执行迁移：
```bash
flask db upgrade
```

### 2. 静态文件
如果修改了静态文件（CSS/JS），可能需要清理浏览器缓存：
```bash
# 可以添加版本号到静态文件URL
# 或者在nginx配置中添加缓存控制
```

### 3. 长时间运行的请求
如果用户正在上传大文件或执行长时间操作：
- Gunicorn会等待当前请求完成
- 新请求会由新worker处理
- 不会中断正在进行的操作

### 4. 回滚方案
如果部署失败，可以快速回滚：

```bash
# 方式1：使用备份
cp -r backups/app_YYYYMMDD_HHMMSS/* app/

# 方式2：使用git
git reset --hard HEAD~1

# 然后重启
kill -HUP $(cat logs/gunicorn.pid)
```

## 🔍 监控和验证

### 检查服务状态
```bash
# 查看进程
ps aux | grep gunicorn

# 查看端口
ss -tlnp | grep :5000

# 查看worker数量
pgrep -f "gunicorn.*run:app" | wc -l
```

### 查看日志
```bash
# 实时查看错误日志
tail -f logs/gunicorn_error.log

# 查看访问日志
tail -f logs/gunicorn_access.log

# 查看最近20行错误
tail -20 logs/gunicorn_error.log
```

### 测试服务
```bash
# 测试首页
curl http://localhost:5000

# 测试API
curl http://localhost:5000/annotation/patients
```

## 🆚 不同部署方式对比

| 方式 | 停机时间 | 用户体验 | 适用场景 |
|------|---------|---------|---------|
| **优雅重启 (HUP)** | 0-2秒 | ✅ 无感知 | **推荐：日常更新** |
| 完全重启 | 5-10秒 | ⚠️ 短暂中断 | 配置变更 |
| 滚动重启 | 0秒 | ✅ 无感知 | 大规模部署 |

## 💡 最佳实践

### 1. 部署时机
- ✅ **低峰期部署**：选择用户较少的时间段
- ✅ **分批部署**：如果有多个服务器，分批更新
- ✅ **灰度发布**：先更新测试环境，再更新生产环境

### 2. 代码管理
- ✅ **版本控制**：使用git管理代码
- ✅ **代码审查**：部署前检查代码
- ✅ **测试验证**：在测试环境先验证

### 3. 监控告警
- ✅ **日志监控**：实时查看错误日志
- ✅ **性能监控**：监控响应时间和错误率
- ✅ **用户反馈**：部署后关注用户反馈

### 4. 回滚准备
- ✅ **备份代码**：部署前自动备份
- ✅ **备份数据库**：重要数据变更前备份
- ✅ **回滚脚本**：准备快速回滚方案

## 🐛 常见问题

### Q: 部署后服务无法访问？
**A**: 检查：
1. 进程是否运行：`ps aux | grep gunicorn`
2. 端口是否监听：`ss -tlnp | grep :5000`
3. 查看错误日志：`tail -20 logs/gunicorn_error.log`

### Q: 部署后代码没有更新？
**A**: 可能原因：
1. 代码文件没有保存
2. Python缓存（.pyc文件），删除缓存：`find . -name "*.pyc" -delete`
3. 浏览器缓存，强制刷新（Ctrl+F5）

### Q: 优雅重启失败？
**A**: 回退方案：
```bash
# 完全重启
bash stop.sh
bash start_production.sh
```

### Q: 如何确认新代码已生效？
**A**: 方法：
1. 在代码中添加日志：`print("新版本已部署")`
2. 查看日志：`tail -f logs/gunicorn_error.log`
3. 测试新功能是否正常

## 📚 相关命令

```bash
# 启动服务
bash start_production.sh

# 停止服务
bash stop.sh

# 零停机部署
bash deploy.sh

# 查看状态
ps aux | grep gunicorn
ss -tlnp | grep :5000

# 查看日志
tail -f logs/gunicorn_error.log
```

## 🎓 总结

**零停机部署的核心**：
1. 使用 `kill -HUP` 进行优雅重启
2. 新worker启动后再关闭旧worker
3. 用户请求无缝切换，无感知

**推荐流程**：
```bash
# 1. 修复bug，测试通过
# 2. 提交代码（git commit）
# 3. 运行部署脚本
bash deploy.sh
# 4. 验证功能
# 5. 完成！
```
