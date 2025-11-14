from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import os
from datetime import datetime, timedelta

# 加载环境变量文件
try:
    from dotenv import load_dotenv
    # 加载项目根目录下的.env文件
    basedir = os.path.dirname(os.path.dirname(__file__))
    env_path = os.path.join(basedir, '.env')
    if os.path.exists(env_path):
        load_dotenv(env_path)
        print(f"[配置] ✅ 已加载环境变量文件: {env_path}")
        
        # 显示大模型配置状态
        llm_provider = os.getenv('LLM_PROVIDER', '')
        llm_api_key = os.getenv('LLM_API_KEY', '')
        if llm_provider and llm_api_key and llm_api_key != 'your_api_key_here':
            llm_model = os.getenv('LLM_MODEL', '默认模型')
            print(f"[大模型] ✅ 已配置: 提供商={llm_provider}, 模型={llm_model}")
            print(f"[大模型] ✅ API密钥: {'已设置' if llm_api_key else '未设置'}")
        else:
            print(f"[大模型] ⚠️ 未配置大模型API（LLM_PROVIDER或LLM_API_KEY未设置）")
            print(f"[大模型] 💡 提示: 在.env文件中设置LLM_PROVIDER和LLM_API_KEY以启用自动填充功能")
    else:
        print(f"[配置] ⚠️ 未找到.env文件: {env_path}，将使用系统环境变量")
except ImportError:
    print("[配置] ⚠️ python-dotenv未安装，将使用系统环境变量")
    print("[配置] 提示: 运行 'pip install python-dotenv' 以支持.env文件")

db = SQLAlchemy()
login_manager = LoginManager()

def create_app():
    # 获取项目根目录
    basedir = os.path.dirname(os.path.dirname(__file__))
    
    # 指定template_folder和static_folder为项目根目录下的文件夹
    app = Flask(__name__, 
                template_folder=os.path.join(basedir, 'templates'),
                static_folder=os.path.join(basedir, 'static'))
    
    # 从环境变量读取配置，如果没有则使用默认值
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-change-this-in-production')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('SQLALCHEMY_DATABASE_URI', 'sqlite:///medical_annotation.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static', 'uploads')
    max_content_length = os.getenv('MAX_CONTENT_LENGTH')
    app.config['MAX_CONTENT_LENGTH'] = int(max_content_length) if max_content_length else 200 * 1024 * 1024  # 200MB max file size
    
    # 确保上传文件夹存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'medical_records'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'oral_images'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'facial_images'), exist_ok=True)
    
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
        
        # 显示大模型配置状态（在worker启动时）
        llm_provider = os.getenv('LLM_PROVIDER', '')
        llm_api_key = os.getenv('LLM_API_KEY', '')
        if llm_provider and llm_api_key and llm_api_key != 'your_api_key_here':
            llm_model = os.getenv('LLM_MODEL', '默认模型')
            print(f"[大模型] ✅ 已配置: 提供商={llm_provider}, 模型={llm_model}")
            print(f"[大模型] ✅ API密钥: 已设置")
            print(f"[大模型] 💡 自动填充功能已启用")
        else:
            print(f"[大模型] ⚠️ 未配置大模型API（LLM_PROVIDER或LLM_API_KEY未设置）")
            print(f"[大模型] 💡 提示: 在.env文件中设置LLM_PROVIDER和LLM_API_KEY以启用自动填充功能")
        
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

