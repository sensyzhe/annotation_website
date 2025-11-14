# 🚀 零停机部署快速指南

## 最简单的方式

修复bug后，运行：

```bash
bash quick_deploy.sh
```

就这么简单！✅

## 详细说明

### 零停机部署原理

使用Gunicorn的**优雅重启（Graceful Reload）**功能：

1. 发送 `HUP` 信号给主进程
2. 新worker启动（加载新代码）
3. 新请求 → 新worker处理
4. 旧请求 → 旧worker继续处理直到完成
5. 旧worker关闭
6. **用户无感知，服务不中断** ⚡

### 三种部署方式

#### 1. 快速部署（推荐日常使用）
```bash
bash quick_deploy.sh
```
- ✅ 最简单
- ✅ 零停机
- ⚠️ 不备份代码

#### 2. 完整部署（推荐重要更新）
```bash
bash deploy.sh
```
- ✅ 自动备份
- ✅ 代码检查
- ✅ 零停机
- ✅ 自动回滚

#### 3. 手动部署
```bash
# 1. 更新代码
git pull  # 或手动编辑

# 2. 优雅重启
kill -HUP $(cat logs/gunicorn.pid)

# 3. 验证
ss -tlnp | grep :5000
```

### 回滚

如果部署后发现问题：

```bash
bash rollback.sh
```

### 检查服务状态

```bash
# 查看进程
ps aux | grep gunicorn

# 查看端口
ss -tlnp | grep :5000

# 查看日志
tail -f logs/gunicorn_error.log
```

## ⚠️ 注意事项

1. **确保服务正在运行**：部署前检查 `ps aux | grep gunicorn`
2. **测试代码**：部署前在本地测试
3. **查看日志**：部署后检查错误日志
4. **数据库迁移**：如果修改了模型，先执行 `flask db upgrade`

## 📝 完整文档

详细说明请查看：`DEPLOYMENT_GUIDE.md`

