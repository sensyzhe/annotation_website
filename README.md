# 口腔医学数据标注系统

一个基于Flask的口腔医学数据标注Web应用，支持病历图片信息提取和口腔图片病灶标注。

## 功能特性

- **用户认证系统**：注册、登录、登出
- **病历标注**：上传病历图片，提取并填写患者信息、诊断、治疗方案等
- **图片标注**：上传口腔图片，使用矩形框标注病灶位置，支持多种病灶类型和颜色
- **数据管理**：查看、编辑、删除标注记录

## 技术栈

- **后端**：Flask, Flask-SQLAlchemy, Flask-Login
- **数据库**：SQLite
- **前端**：Bootstrap 5, jQuery, HTML5 Canvas
- **部署**：Gunicorn, Nginx

## 安装步骤

### 1. 克隆项目

```bash
cd /home/shenshizhe25/medical_recognition/website
```

### 2. 创建虚拟环境（推荐）

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 创建必要的目录

```bash
mkdir -p static/uploads/medical_records
mkdir -p static/uploads/oral_images
mkdir -p /var/log/gunicorn
```

### 5. 初始化数据库

数据库会在首次运行时自动创建。

## 运行方式

### 开发模式

```bash
python run.py
```

访问 http://localhost:5000

### 生产模式（使用Gunicorn + Nginx）

#### 1. 修改配置

编辑 `gunicorn_config.py` 和 `nginx.conf`，确保路径和域名正确。

#### 2. 启动Gunicorn

```bash
chmod +x start.sh stop.sh
./start.sh
```

或直接运行：

```bash
gunicorn -c gunicorn_config.py wsgi:app
```

#### 3. 配置Nginx

将 `nginx.conf` 复制到Nginx配置目录：

```bash
sudo cp nginx.conf /etc/nginx/sites-available/medical_annotation
sudo ln -s /etc/nginx/sites-available/medical_annotation /etc/nginx/sites-enabled/
sudo nginx -t  # 测试配置
sudo systemctl reload nginx  # 重载配置
```

#### 4. 停止服务

```bash
./stop.sh
```

## 项目结构

```
website/
├── app/
│   ├── __init__.py          # Flask应用初始化
│   ├── models.py            # 数据库模型
│   └── routes.py            # 路由和视图函数
├── static/
│   ├── css/
│   │   └── style.css        # 自定义样式
│   └── uploads/             # 上传文件存储
│       ├── medical_records/ # 病历图片
│       └── oral_images/     # 口腔图片
├── templates/               # HTML模板
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── index.html
│   ├── medical_records.html
│   ├── medical_record.html
│   ├── oral_images.html
│   └── oral_image.html
├── config.py                # 配置文件
├── wsgi.py                  # WSGI入口
├── run.py                   # 开发服务器入口
├── gunicorn_config.py       # Gunicorn配置
├── nginx.conf               # Nginx配置示例
├── requirements.txt         # Python依赖
├── start.sh                 # 启动脚本
├── stop.sh                  # 停止脚本
└── README.md                # 说明文档
```

## 使用说明

### 病历标注

1. 点击"病历标注"进入病历管理页面
2. 上传病历图片（支持PNG、JPG、JPEG、GIF、BMP格式）
3. 在标注页面左侧查看图片，右侧填写表格信息：
   - 患者基本信息：姓名、病历号、年龄、性别
   - 主诉
   - 现病史
   - 既往史
   - 诊断结果
   - 治疗方案
   - 用药情况
   - 备注
4. 点击"保存标注"按钮保存数据

### 图片标注

1. 点击"图片标注"进入口腔图片管理页面
2. 上传口腔图片
3. 在标注页面：
   - 右侧选择病灶类型（龋齿、牙周炎、口腔溃疡等）
   - 选择标注框颜色
   - 在图片上拖拽鼠标绘制矩形框
   - 可选择添加备注
   - 查看已有标注列表
4. 点击"保存标注"按钮保存数据

### 病灶类型

系统预设了以下病灶类型：
- 龋齿
- 牙周炎
- 口腔溃疡
- 牙龈炎
- 牙结石
- 智齿
- 根尖周炎
- 牙髓炎
- 其他

可在代码中根据需要修改或添加。

## 注意事项

1. 修改 `app/__init__.py` 中的 `SECRET_KEY` 为随机字符串（生产环境）
2. 确保上传目录有写入权限
3. 单个文件上传大小限制为200MB，可在配置中修改（见CONFIG_GUIDE.md）
4. 生产环境建议使用PostgreSQL或MySQL替代SQLite
5. 建议配置HTTPS以确保数据传输安全

## 许可证

MIT License

