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
    
    from app.routes import main
    app.register_blueprint(main, url_prefix='/annotation')
    
    with app.app_context():
        db.create_all()
    
    return app

