from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import os
from datetime import datetime, timedelta

db = SQLAlchemy()
login_manager = LoginManager()

def create_app():
    # 获取项目根目录
    basedir = os.path.dirname(os.path.dirname(__file__))
    
    # 指定template_folder和static_folder为项目根目录下的文件夹
    app = Flask(__name__, 
                template_folder=os.path.join(basedir, 'templates'),
                static_folder=os.path.join(basedir, 'static'))
    
    app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///medical_annotation.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static', 'uploads')
    app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB max file size
    
    # 确保上传文件夹存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'medical_records'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'oral_images'), exist_ok=True)
    
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'main.login'
    login_manager.login_message = '请先登录'
    
    # 添加Jinja2过滤器：将UTC时间转换为北京时间
    @app.template_filter('beijing_time')
    def beijing_time_filter(utc_time, format='%Y-%m-%d %H:%M'):
        """将UTC时间转换为北京时间（UTC+8）"""
        if utc_time is None:
            return ''
        # UTC时间加8小时 = 北京时间
        beijing_time = utc_time + timedelta(hours=8)
        return beijing_time.strftime(format)
    
    # 添加Jinja2过滤器：解析JSON字符串
    @app.template_filter('from_json')
    def from_json_filter(json_str):
        """将JSON字符串解析为Python对象"""
        import json
        if json_str is None or json_str == '':
            return {}
        try:
            return json.loads(json_str)
        except:
            return {}
    
    from app.routes import main
    app.register_blueprint(main, url_prefix='/annotation')
    
    with app.app_context():
        db.create_all()
        
        # 预加载OCR引擎（避免首次请求延迟）
        # 注意：在多进程环境下（Gunicorn），每个worker会单独初始化一次
        try:
            from app.ocr_utils import init_ocr
            print("[启动] 预加载OCR引擎...")
            ocr_engine = init_ocr()
            if ocr_engine:
                print("[启动] ✅ OCR引擎预加载完成")
            else:
                print("[启动] ⚠️ OCR引擎预加载失败（可能未安装EasyOCR）")
        except Exception as e:
            print(f"[启动] ⚠️ OCR预加载出错（不影响应用启动）: {type(e).__name__}: {e}")
    
    return app

