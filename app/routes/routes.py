from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file, copy_current_request_context, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from app import db, login_manager
from app.models import User, Patient, MedicalRecord, MedicalRecordImage, OralImage, Annotation, BugReport
from app.services.patient_service import check_and_update_patient_review, check_and_update_patient_status
import os
import json
import csv
import zipfile
from io import BytesIO, StringIO
from datetime import datetime, timedelta
import threading

main = Blueprint('main', __name__)

def to_beijing_time(utc_time):
    """将UTC时间转换为北京时间（UTC+8）"""
    if utc_time is None:
        return None
    return utc_time + timedelta(hours=8)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

@main.route('/')
def index():
    if current_user.is_authenticated:
        # 审核人直接跳转到审核工作台
        if current_user.role == 'reviewer':
            return redirect(url_for('main.review_dashboard'))
        return render_template('index.html')
    return redirect(url_for('main.login'))

@main.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role', 'user')
        
        if not all([username, password, confirm_password]):
            flash('所有字段都必须填写', 'danger')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('两次密码输入不一致', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return render_template('register.html')
        
        # 角色校验
        allowed_roles = {'uploader', 'annotator', 'reviewer', 'admin', 'user'}
        if role not in allowed_roles:
            role = 'user'
        user = User(username=username, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('main.login'))
    
    return render_template('register.html')

@main.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        # 根据用户角色跳转到不同页面
        if current_user.role == 'reviewer':
            return redirect(url_for('main.review_dashboard'))
        else:
            return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash('登录成功！', 'success')
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            # 根据用户角色跳转到不同页面
            elif user.role == 'reviewer':
                return redirect(url_for('main.review_dashboard'))
            else:
                return redirect(url_for('main.index'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('login.html')

@main.route('/logout')
@login_required
def logout():
    try:
        logout_user()
        # 清理session，确保完全退出
        from flask import session
        session.clear()
        flash('已退出登录', 'info')
        return redirect(url_for('main.login'))
    except Exception as e:
        print(f"[登出] 登出失败: {e}")
        import traceback
        print(f"[登出] 错误堆栈:\n{traceback.format_exc()}")
        # 即使出错也尝试重定向到登录页
        from flask import session
        session.clear()
        return redirect(url_for('main.login'))

@main.route('/account/settings')
@login_required
def account_settings():
    return render_template('account_settings.html')

@main.route('/account/change_password', methods=['POST'])
@login_required
def change_password():
    data = request.get_json()
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if not current_password or not new_password:
        return jsonify({'success': False, 'message': '请填写所有字段'}), 400
    
    # 验证当前密码
    if not current_user.check_password(current_password):
        return jsonify({'success': False, 'message': '当前密码错误'}), 400
    
    # 设置新密码
    current_user.set_password(new_password)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '密码修改成功'})

@main.route('/account/delete', methods=['POST'])
@login_required
def delete_account():
    # 不允许管理员自行注销
    if current_user.is_admin():
        return jsonify({'success': False, 'message': '管理员账号不能自行注销'}), 403
    
    user_id = current_user.id
    
    try:
        # 退出登录
        logout_user()
        
        # 删除用户
        user = User.query.get(user_id)
        if user:
            db.session.delete(user)
            db.session.commit()
        
        return jsonify({'success': True, 'message': '账号已注销'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'注销失败: {str(e)}'}), 500

# 病历标注相关路由

# 病人管理路由

# 病人管理路由
# 注意：此路由已被 app/routes/patient.py 中的新路由替代
# 已删除旧路由以避免冲突，新路由会处理所有 /patients 请求
# 旧路由代码已移除，请查看 app/routes/patient.py 中的新实现

# 注意：此路由已被 app/routes/patient.py 中的新路由替代
# 保留此函数仅用于向后兼容，但实际不会被执行（新路由优先级更高）
@main.route('/patient/create', methods=['POST'])
@login_required
def create_patient_old():
    print(f"[上传] ========== 收到上传请求 ==========")
    print(f"[上传] 请求方法: {request.method}")
    print(f"[上传] Content-Type: {request.content_type}")
    print(f"[上传] request.form keys: {list(request.form.keys())}")
    print(f"[上传] request.files keys: {list(request.files.keys())}")
    
    if not require_uploader():
        return jsonify({'success': False, 'message': '仅上传者或管理员可上传'}), 403
    
    try:
        # 获取基本信息
        hospital_name = request.form.get('hospital_name', '').strip()
        internal_record_id = request.form.get('internal_record_id', '').strip()
        doctor_name = request.form.get('doctor_name', '').strip()
        patient_name = request.form.get('patient_name', '').strip()
        gender = request.form.get('gender', '').strip()
        age = request.form.get('age', '').strip()
        birth_date = request.form.get('birth_date', '').strip()
        ethnicity = request.form.get('ethnicity', '').strip()
        occupation = request.form.get('occupation', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        visit_date = request.form.get('visit_date', '').strip()
        
        # 检查病历号是否已存在
        if not internal_record_id:
            print(f"[上传] 错误：病历号为空")
            return jsonify({'success': False, 'message': '请输入院内病历号'}), 400
        
        # 检查病历号是否已存在（刷新session确保获取最新数据）
        db.session.expire_all()  # 清除session缓存，确保查询最新数据
        existing_patient = Patient.query.filter_by(internal_record_id=internal_record_id).first()
        if existing_patient:
            print(f"[上传] 错误：病历号 '{internal_record_id}' 已存在")
            return jsonify({'success': False, 'message': f'病历号 "{internal_record_id}" 已存在，请使用其他病历号'}), 400
        
        # 检查文件
        print(f"[上传] 检查上传的文件...")
        print(f"[上传] request.files keys: {list(request.files.keys())}")
        
        if 'medical_images' not in request.files:
            print(f"[上传] 错误：缺少medical_images字段")
            return jsonify({'success': False, 'message': '请选择病历图片'}), 400
        
        if 'oral_images' not in request.files:
            print(f"[上传] 错误：缺少oral_images字段")
            return jsonify({'success': False, 'message': '请选择口腔图片'}), 400
        
        medical_files = request.files.getlist('medical_images')
        oral_files = request.files.getlist('oral_images')
        
        # 获取面部图片（支持多张）
        facial_frontal_files = request.files.getlist('facial_frontal')
        facial_lateral_files = request.files.getlist('facial_lateral')
        facial_smile_files = request.files.getlist('facial_smile')
        
        # 过滤掉空文件
        facial_frontal_files = [f for f in facial_frontal_files if f.filename]
        facial_lateral_files = [f for f in facial_lateral_files if f.filename]
        facial_smile_files = [f for f in facial_smile_files if f.filename]
        
        total_facial = len(facial_frontal_files) + len(facial_lateral_files) + len(facial_smile_files)
        
        print(f"[上传] 获取到文件列表 - 病历: {len(medical_files)}个, 口腔: {len(oral_files)}个, 面部: {total_facial}个 (正面:{len(facial_frontal_files)}, 侧面:{len(facial_lateral_files)}, 微笑:{len(facial_smile_files)})")
        
        # 过滤掉空文件
        medical_files = [f for f in medical_files if f.filename]
        oral_files = [f for f in oral_files if f.filename]
        
        print(f"[上传] 过滤后 - 病历: {len(medical_files)}个, 口腔: {len(oral_files)}个")
        
        if len(medical_files) == 0:
            print(f"[上传] 错误：病历图片为空")
            return jsonify({'success': False, 'message': '请至少上传一张病历图片'}), 400
        
        if len(oral_files) == 0:
            print(f"[上传] 错误：口腔图片为空")
            return jsonify({'success': False, 'message': '请至少上传一张口腔图片'}), 400
        
        # 检查文件格式
        invalid_medical = [f.filename for f in medical_files if not allowed_file(f.filename)]
        if invalid_medical:
            print(f"[上传] 错误：病历图片格式不支持: {invalid_medical}")
            return jsonify({'success': False, 'message': f'病历图片格式不支持: {", ".join(invalid_medical)}'}), 400
        
        invalid_oral = [f.filename for f in oral_files if not allowed_file(f.filename)]
        if invalid_oral:
            print(f"[上传] 错误：口腔图片格式不支持: {invalid_oral}")
            return jsonify({'success': False, 'message': f'口腔图片格式不支持: {", ".join(invalid_oral)}'}), 400
        
        print(f"[上传] 验证通过，开始处理，病历号: {internal_record_id}, 病历图片: {len(medical_files)}张, 口腔图片: {len(oral_files)}张")
        
        # 创建病人记录（包含基本信息）
        # 注意：patient_id字段在数据库中仍存在但不再使用，使用internal_record_id作为临时值避免NOT NULL约束错误
        patient = Patient(
            patient_id=internal_record_id,  # 临时使用internal_record_id避免NOT NULL约束错误
            uploader_id=current_user.id,
            status='pending',
            hospital_name=hospital_name or None,
            internal_record_id=internal_record_id,
            doctor_name=doctor_name or None,
            patient_name=patient_name or None,
            gender=gender or None,
            age=age or None,
            birth_date=birth_date or None,
            ethnicity=ethnicity or None,
            occupation=occupation or None,
            phone=phone or None,
            address=address or None,
            visit_date=visit_date or None
        )
        db.session.add(patient)
        db.session.flush()  # 获取patient.id
        print(f"[上传] 病人记录已创建: {patient.id}")
        
        # 保存病历图片（支持多张）
        import time
        from app.models import MedicalRecordImage
        
        medical_paths = []
        
        print(f"[上传] 开始保存病历图片...")
        # 使用配置的 UPLOAD_FOLDER 而不是硬编码路径
        upload_folder = current_app.config['UPLOAD_FOLDER']
        medical_records_dir = os.path.join(upload_folder, 'medical_records')
        os.makedirs(medical_records_dir, exist_ok=True)
        
        for idx, medical_file in enumerate(medical_files):
            medical_filename = secure_filename(medical_file.filename)
            medical_filename = f"{int(time.time())}_{idx}_{medical_filename}"
            medical_path = os.path.join('uploads', 'medical_records', medical_filename)
            abs_medical_path = os.path.join(upload_folder, 'medical_records', medical_filename)
            medical_file.save(abs_medical_path)
            medical_paths.append(medical_path)
            print(f"[上传] 病历图片{idx+1}已保存: {medical_path}")
        
        # 创建病历记录（第一张图片作为主图片用于兼容）
        medical_record = MedicalRecord(
            patient_id=patient.id,
            image_path=medical_paths[0] if medical_paths else ''
        )
        
        db.session.add(medical_record)
        db.session.flush()  # 获取medical_record.id
        
        # 创建病历图片记录
        for idx, medical_path in enumerate(medical_paths):
            medical_record_image = MedicalRecordImage(
                medical_record_id=medical_record.id,
                image_path=medical_path,
                image_order=idx
            )
            db.session.add(medical_record_image)
        
        # 保存面部图片（支持多张）
        print(f"[上传] 开始保存面部图片...")
        facial_images_config = [
            ('frontal', facial_frontal_files, '正面照'),
            ('lateral', facial_lateral_files, '侧面照'),
            ('smile', facial_smile_files, '微笑照')
        ]
        
        # 确保目录存在（使用配置的 UPLOAD_FOLDER）
        upload_folder = current_app.config['UPLOAD_FOLDER']
        abs_facial_dir = os.path.join(upload_folder, 'facial_images')
        os.makedirs(abs_facial_dir, exist_ok=True)
        
        for photo_type, facial_files, label in facial_images_config:
            for idx, facial_file in enumerate(facial_files):
                if facial_file and facial_file.filename:
                    facial_filename = secure_filename(facial_file.filename)
                    facial_filename = f"{int(time.time())}_{photo_type}_{idx}_{facial_filename}"
                    facial_path = os.path.join('uploads', 'facial_images', facial_filename)
                    
                    abs_facial_path = os.path.join(upload_folder, 'facial_images', facial_filename)
                    facial_file.save(abs_facial_path)
                    time.sleep(0.01)
                    
                    facial_image = OralImage(
                        patient_id=patient.id,
                        image_path=facial_path,
                        image_type='facial',
                        photo_type=photo_type
                    )
                    db.session.add(facial_image)
                    print(f"[上传] 面部图片已保存: {facial_path} ({label} #{idx+1})")
        
        # 保存口腔内图片
        print(f"[上传] 开始保存口腔内图片...")
        # 使用配置的 UPLOAD_FOLDER
        upload_folder = current_app.config['UPLOAD_FOLDER']
        oral_images_dir = os.path.join(upload_folder, 'oral_images')
        os.makedirs(oral_images_dir, exist_ok=True)
        
        for oral_file in oral_files:
            oral_filename = secure_filename(oral_file.filename)
            oral_filename = f"{int(time.time())}_{oral_filename}"
            oral_path = os.path.join('uploads', 'oral_images', oral_filename)
            abs_oral_path = os.path.join(upload_folder, 'oral_images', oral_filename)
            oral_file.save(abs_oral_path)
            time.sleep(0.01)  # 避免文件名冲突
            
            oral_image = OralImage(
                patient_id=patient.id,
                image_path=oral_path,
                image_type='intraoral',
                photo_type=None
            )
            db.session.add(oral_image)
        
        print(f"[上传] 提交数据库事务...")
        try:
            db.session.commit()
            print(f"[上传] 数据库提交成功！病人ID: {patient.id}, 病历ID: {medical_record.id}")
        except Exception as commit_error:
            db.session.rollback()
            print(f"[上传] 数据库提交失败: {commit_error}")
            raise commit_error
        
        print(f"[上传] 完成！病人ID: {patient.id}")
        
        # 后台异步执行OCR识别（不阻塞上传响应）
        def background_ocr_task(record_id, image_paths_list):
            """后台OCR任务：识别所有病历图片并保存结果（独立应用上下文，支持并发）"""
            print(f"[OCR后台任务] 开始处理病历ID: {record_id}, 共{len(image_paths_list)}张图片")
            try:
                # 创建独立的应用上下文（避免与主请求冲突）
                from flask import current_app
                # 使用current_app而不是create_app，因为已经在Flask应用上下文中
                with current_app.app_context():
                    from app.models import MedicalRecord
                    from app.ocr_utils import extract_text_from_image
                    
                    record = MedicalRecord.query.get(record_id)
                    if not record:
                        print(f"[OCR后台任务] ⚠️ 病历记录不存在: {record_id}")
                        return
                    
                    ocr_results = []
                    # 使用配置的 UPLOAD_FOLDER
                    upload_folder = current_app.config['UPLOAD_FOLDER']
                    
                    for idx, medical_path in enumerate(image_paths_list):
                        # medical_path 格式: uploads/medical_records/filename.png
                        path_parts = medical_path.split(os.sep)
                        if len(path_parts) >= 2:
                            subdir = path_parts[1]  # medical_records
                            filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                            abs_medical_path = os.path.join(upload_folder, subdir, filename)
                        else:
                            abs_medical_path = os.path.join(upload_folder, os.path.basename(medical_path))
                        
                        if not os.path.exists(abs_medical_path):
                            print(f"[OCR后台任务] ⚠️ 图片文件不存在: {abs_medical_path}")
                            ocr_results.append({
                                'image_index': idx + 1,
                                'image_path': medical_path,
                                'error': '图片文件不存在'
                            })
                            continue
                        
                        print(f"[OCR后台任务] 准备OCR识别第{idx+1}张图片: {abs_medical_path}")
                        try:
                            texts, full_text = extract_text_from_image(abs_medical_path)
                            
                            if full_text:
                                ocr_results.append({
                                    'image_index': idx + 1,
                                    'image_path': medical_path,
                                    'text_count': len(texts),
                                    'full_text': full_text,  # 完整文本（不限制长度）
                                    'all_texts': texts,  # 所有文本行
                                })
                                print(f"[OCR后台任务] ✅ 第{idx+1}张图片OCR识别完成: {len(texts)}行文字")
                            else:
                                print(f"[OCR后台任务] ⚠️ 第{idx+1}张图片OCR未识别到文字")
                                ocr_results.append({
                                    'image_index': idx + 1,
                                    'image_path': medical_path,
                                    'text_count': 0,
                                    'full_text': '',
                                    'all_texts': [],
                                })
                        except Exception as ocr_error:
                            print(f"[OCR后台任务] ❌ 第{idx+1}张图片OCR识别失败: {type(ocr_error).__name__}: {ocr_error}")
                            import traceback
                            print(f"[OCR后台任务] OCR错误堆栈:\n{traceback.format_exc()}")
                            ocr_results.append({
                                'image_index': idx + 1,
                                'image_path': medical_path,
                                'error': f'OCR识别失败: {str(ocr_error)[:100]}'
                            })
                    
                    # 保存OCR结果到数据库
                    try:
                        record.ocr_results = json.dumps(ocr_results, ensure_ascii=False)
                        db.session.commit()
                        print(f"[OCR后台任务] ✅ OCR结果已保存到病历ID: {record_id}, 共{len(ocr_results)}张图片")
                        
                        # OCR完成后，自动调用大模型处理
                        if ocr_results and any(r.get('full_text') for r in ocr_results):
                            print(f"[OCR后台任务] 🚀 开始调用大模型处理OCR文本...")
                            
                            # 更新处理状态
                            record.llm_processing_status = 'processing'
                            record.llm_processing_log = '开始调用大模型API...'
                            db.session.commit()
                            
                            try:
                                from app.llm_utils import parse_ocr_to_medical_record, format_medical_record_data
                                
                                # 合并所有图片的OCR文本
                                all_ocr_text = '\n\n'.join([
                                    r.get('full_text', '') 
                                    for r in ocr_results 
                                    if r.get('full_text')
                                ])
                                
                                if all_ocr_text:
                                    # 更新日志
                                    record.llm_processing_log = f'OCR文本已合并（{len(all_ocr_text)}字符），正在调用大模型解析...'
                                    db.session.commit()
                                    
                                    # 调用大模型解析
                                    parsed_data = parse_ocr_to_medical_record(all_ocr_text)
                                    
                                    if parsed_data:
                                        # 更新日志
                                        record.llm_processing_log = '大模型解析完成，正在格式化数据...'
                                        db.session.commit()
                                        
                                        # 格式化数据
                                        formatted_data = format_medical_record_data(parsed_data)
                                        
                                        # 更新日志
                                        record.llm_processing_log = f'数据格式化完成，正在填充到表单（{len(formatted_data)}个字段）...'
                                        db.session.commit()
                                        
                                        # 保存自动填充结果
                                        record.auto_filled_data = json.dumps(formatted_data, ensure_ascii=False)
                                        
                                        # 自动填充到病历字段（只填充空字段）
                                        updated_fields = []
                                        for field, value in formatted_data.items():
                                            if value:
                                                # 检查字段是否在数据库中
                                                if hasattr(record, field):
                                                    current_value = getattr(record, field)
                                                    if not current_value:  # 只填充空字段
                                                        # 确保列表和字典类型转换为JSON字符串
                                                        if isinstance(value, (list, dict)):
                                                            value = json.dumps(value, ensure_ascii=False)
                                                        setattr(record, field, value)
                                                        updated_fields.append(field)
                                                # 如果字段不在数据库中，但存储在 JSON 中，也需要记录（用于前端填充）
                                                elif field in ['eo_frontal', 'eo_frontal_detail', 'eo_profile', 'eo_lip', 'eo_lip_mm',
                                                              'eo_mentolabial', 'eo_mentolabial_fossa', 'eo_lip_teeth_static',
                                                              'eo_lip_teeth_static_mm', 'eo_lip_teeth_dynamic', 'eo_lip_teeth_dynamic_mm',
                                                              'tmj_tenderness', 'tmj_tenderness_site', 'tmj_tenderness_degree',
                                                              'tmj_mouth_open', 'tmj_mouth_type', 'tmj_mouth_side', 'tmj_mouth_distance',
                                                              'tmj_click', 'tmj_click_side', 'tmj_click_time', 'tmj_click_nature']:
                                                    # 这些字段存储在 facial_examination JSON 中，记录用于前端填充
                                                    updated_fields.append(field)
                                        
                                        # 更新状态
                                        record.llm_processing_status = 'completed'
                                        record.llm_processing_log = f'✅ 自动填充完成，已填充 {len(updated_fields)} 个字段: {", ".join(updated_fields)}'
                                        
                                        db.session.commit()
                                        print(f"[OCR后台任务] ✅ 大模型自动填充完成，已填充 {len(updated_fields)} 个字段: {', '.join(updated_fields)}")
                                    else:
                                        record.llm_processing_status = 'failed'
                                        record.llm_processing_log = '❌ 大模型解析失败，未生成自动填充数据'
                                        db.session.commit()
                                        print(f"[OCR后台任务] ⚠️ 大模型解析失败，未生成自动填充数据")
                                else:
                                    record.llm_processing_status = 'failed'
                                    record.llm_processing_log = '❌ OCR文本为空，跳过大模型处理'
                                    db.session.commit()
                                    print(f"[OCR后台任务] ⚠️ OCR文本为空，跳过大模型处理")
                            except Exception as llm_error:
                                record.llm_processing_status = 'failed'
                                record.llm_processing_log = f'❌ 大模型处理失败: {type(llm_error).__name__}: {str(llm_error)[:200]}'
                                db.session.commit()
                                print(f"[OCR后台任务] ⚠️ 大模型处理失败: {type(llm_error).__name__}: {llm_error}")
                                import traceback
                                print(f"[OCR后台任务] 大模型错误堆栈:\n{traceback.format_exc()}")
                                # 大模型处理失败不影响OCR结果保存
                                db.session.rollback()
                                # 重新保存OCR结果（因为rollback了）
                                record.ocr_results = json.dumps(ocr_results, ensure_ascii=False)
                                record.llm_processing_status = 'failed'
                                record.llm_processing_log = f'❌ 处理失败: {type(llm_error).__name__}'
                                db.session.commit()
                    except Exception as save_error:
                        db.session.rollback()
                        print(f"[OCR后台任务] ❌ 保存OCR结果失败: {save_error}")
                        import traceback
                        print(f"[OCR后台任务] 保存错误堆栈:\n{traceback.format_exc()}")
                        
            except Exception as e:
                print(f"[OCR后台任务] ❌ 后台OCR任务出错: {type(e).__name__}: {e}")
                import traceback
                print(f"[OCR后台任务] 错误堆栈:\n{traceback.format_exc()}")
        
        # 启动后台OCR任务（不阻塞请求，使用应用上下文传递）
        from flask import copy_current_request_context
        ocr_thread = threading.Thread(
            target=copy_current_request_context(background_ocr_task),
            args=(medical_record.id, medical_paths),
            daemon=True  # 守护线程，主进程退出时自动退出
        )
        ocr_thread.start()
        print(f"[上传] 后台OCR任务已启动（线程ID: {ocr_thread.ident}），不阻塞上传响应")
        
        response_data = {
            'success': True,
            'message': f'成功添加病人 #{patient.id}，OCR识别正在后台进行中...',
            'patient_id': patient.id
        }
        print(f"[上传] 准备返回响应: {response_data}")
        return jsonify(response_data)
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"[上传] ========== 捕获异常 ==========")
        print(f"[上传] 错误类型: {type(e).__name__}")
        print(f"[上传] 错误消息: {str(e)}")
        print(f"[上传] 错误堆栈:\n{error_trace}")
        
        try:
            db.session.rollback()
        except:
            pass
        
        error_message = f'上传失败：{str(e)}'
        print(f"[上传] 返回错误响应: {error_message}")
        return jsonify({'success': False, 'message': error_message}), 500

@main.route('/patient/<int:patient_id>')
@login_required
def view_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    return render_template('patient_detail.html', patient=patient)

@main.route('/patient/<int:patient_id>/medical_record')
@login_required
def annotate_medical_record(patient_id):
    if not require_annotator():
        flash('仅标注人或管理员可标注', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    patient = Patient.query.get_or_404(patient_id)
    if not patient.medical_record:
        flash('该病人没有病历图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    medical_record = patient.medical_record
    
    return render_template('medical_record.html', patient=patient, record=medical_record)

@main.route('/patient/<int:patient_id>/medical_record/ocr', methods=['GET'])
@login_required
def get_ocr_results(patient_id):
    """获取病历的OCR识别结果"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可查看OCR结果'}), 403
    
    patient = Patient.query.get_or_404(patient_id)
    if not patient.medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历图片'}), 404
    
    medical_record = patient.medical_record
    
    # 解析OCR结果（如果有）
    ocr_results = []
    if medical_record.ocr_results:
        try:
            ocr_results = json.loads(medical_record.ocr_results)
        except Exception as e:
            print(f"[OCR] 解析OCR结果失败: {e}")
            return jsonify({'success': False, 'message': 'OCR结果解析失败'}), 500
    
    # 解析自动填充数据（如果有）
    auto_filled_data = {}
    if medical_record.auto_filled_data:
        try:
            auto_filled_data = json.loads(medical_record.auto_filled_data)
        except Exception as e:
            print(f"[OCR] 解析自动填充数据失败: {e}")
    
    # 判断处理状态（使用llm_processing_status字段）
    status = 'completed'
    
    # 检查OCR结果是否存在
    if not medical_record.ocr_results:
        # OCR结果不存在，检查是否还在处理中
        if medical_record.created_at:
            from datetime import datetime, timedelta
            time_since_created = datetime.utcnow() - medical_record.created_at
            # 如果创建时间在5分钟内，可能还在处理中
            if time_since_created < timedelta(minutes=5):
                status = 'ocr_processing'  # OCR处理中
            else:
                # 超过5分钟还没有OCR结果，可能处理失败或已完成但结果为空
                status = 'completed'
        else:
            status = 'ocr_processing'
    else:
        # OCR结果存在，解析并检查是否有文字
        ocr_results_list = []
        has_ocr_text = False
        try:
            ocr_results_list = json.loads(medical_record.ocr_results)
            if isinstance(ocr_results_list, list):
                # 检查是否有任何OCR结果包含文字
                has_ocr_text = any(
                    isinstance(r, dict) and r.get('full_text', '').strip()
                    for r in ocr_results_list
                )
        except:
            pass
        
        # OCR已完成（无论是否有文字），检查大模型状态
        llm_status = medical_record.llm_processing_status or 'not_started'
        if llm_status == 'processing':
            status = 'llm_processing'  # 大模型处理中
        elif llm_status == 'failed':
            status = 'llm_failed'  # 大模型处理失败
        elif llm_status == 'completed' or medical_record.auto_filled_data:
            status = 'completed'  # 已完成
        elif llm_status == 'not_started':
            # 大模型未开始
            if has_ocr_text:
                # 有OCR文字，检查是否刚完成OCR（可能在等待大模型处理）
                from datetime import datetime, timedelta
                if medical_record.created_at:
                    time_since_created = datetime.utcnow() - medical_record.created_at
                    if time_since_created < timedelta(minutes=2):
                        status = 'llm_processing'  # 可能刚完成OCR，大模型即将开始
                    else:
                        status = 'llm_failed'  # 超过2分钟还没开始处理，可能失败
            else:
                # 没有OCR文字，OCR已完成，不需要大模型处理
                status = 'completed'
    
    return jsonify({
        'success': True,
        'ocr_results': ocr_results,
        'has_ocr': len(ocr_results) > 0,
        'auto_filled_data': auto_filled_data,
        'has_auto_filled': len(auto_filled_data) > 0,
        'status': status,  # 'ocr_processing', 'llm_processing', 'completed', 'llm_failed'
        'llm_status': medical_record.llm_processing_status or 'not_started',  # 大模型处理状态
        'llm_log': medical_record.llm_processing_log or ''  # 大模型处理日志
    })

@main.route('/patient/<int:patient_id>/medical_record/auto_fill', methods=['POST'])
@login_required
def auto_fill_medical_record(patient_id):
    """使用大模型自动填充病历表单"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用自动填充'}), 403
    
    patient = Patient.query.get_or_404(patient_id)
    if not patient.medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历图片'}), 404
    
    medical_record = patient.medical_record
    
    # 检查是否有自动填充数据
    if not medical_record.auto_filled_data:
        # 如果没有，尝试从OCR结果生成
        if not medical_record.ocr_results:
            return jsonify({'success': False, 'message': '暂无OCR结果，无法自动填充'}), 400
        
        try:
            from app.llm_utils import parse_ocr_to_medical_record, format_medical_record_data
            
            ocr_results = json.loads(medical_record.ocr_results)
            all_ocr_text = '\n\n'.join([
                r.get('full_text', '') 
                for r in ocr_results 
                if r.get('full_text')
            ])
            
            if not all_ocr_text:
                return jsonify({'success': False, 'message': 'OCR文本为空，无法自动填充'}), 400
            
            # 调用大模型解析
            parsed_data = parse_ocr_to_medical_record(all_ocr_text)
            if not parsed_data:
                return jsonify({'success': False, 'message': '大模型解析失败'}), 500
            
            # 格式化数据
            formatted_data = format_medical_record_data(parsed_data)
            medical_record.auto_filled_data = json.dumps(formatted_data, ensure_ascii=False)
            db.session.commit()
        except Exception as e:
            print(f"[自动填充] ❌ 生成自动填充数据失败: {e}")
            import traceback
            print(f"[自动填充] 错误堆栈:\n{traceback.format_exc()}")
            return jsonify({'success': False, 'message': f'生成自动填充数据失败: {str(e)}'}), 500
    
    # 解析自动填充数据
    try:
        auto_filled_data = json.loads(medical_record.auto_filled_data)
    except Exception as e:
        return jsonify({'success': False, 'message': '自动填充数据解析失败'}), 500
    
    # 将自动填充数据应用到病历字段（只填充空字段）
    updated_fields = []
    for field, value in auto_filled_data.items():
        if value and hasattr(medical_record, field):
            current_value = getattr(medical_record, field)
            if not current_value:  # 只填充空字段
                setattr(medical_record, field, value)
                updated_fields.append(field)
    
    try:
        db.session.commit()
        return jsonify({
            'success': True,
            'message': f'自动填充成功，已填充 {len(updated_fields)} 个字段',
            'updated_fields': updated_fields,
            'auto_filled_data': auto_filled_data
        })
    except Exception as e:
        db.session.rollback()
        print(f"[自动填充] ❌ 保存失败: {e}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500

@main.route('/patient/<int:patient_id>/medical_record/save', methods=['POST'])
@login_required
def save_medical_record(patient_id):
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可保存病历标注'}), 403
    patient = Patient.query.get_or_404(patient_id)
    medical_record = patient.medical_record
    
    if not medical_record:
        return jsonify({'success': False, 'message': '病历不存在'}), 404
    
    if medical_record.annotator_id and medical_record.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以保存'}), 403
    
    # 首次保存时分配标注者
    if not medical_record.annotator_id:
        medical_record.annotator_id = current_user.id
        patient.status = 'in_progress'
    
    data = request.json
    
    # ========== 新增字段：基本信息、主诉、现病史等 ==========
    # 一、基本信息
    medical_record.hospital_name = data.get('hospital_name')
    medical_record.internal_record_id = data.get('internal_record_id')
    medical_record.doctor_name = data.get('doctor_name')
    medical_record.patient_name = data.get('patient_name')
    medical_record.gender = data.get('gender')
    medical_record.age = data.get('age')
    medical_record.birth_date = data.get('birth_date')
    medical_record.ethnicity = data.get('ethnicity')
    medical_record.occupation = data.get('occupation')
    medical_record.phone = data.get('phone')
    medical_record.address = data.get('address')
    medical_record.visit_date = data.get('visit_date')
    
    # 二、主诉
    medical_record.chief_complaint = data.get('chief_complaint')
    medical_record.disease_duration = data.get('disease_duration')
    
    # 三、现病史
    medical_record.present_illness = data.get('present_illness')
    
    # 四、既往史
    medical_record.past_history = data.get('past_history')
    
    # 五、家族史
    medical_record.family_history = data.get('family_history')
    
    # 六、临床检查 - 口腔内检查
    medical_record.periodontal_condition = data.get('periodontal_condition')
    medical_record.dentition_type = data.get('dentition_type')
    medical_record.dentition_completeness = data.get('dentition_completeness')
    medical_record.decayed_teeth = data.get('decayed_teeth')
    medical_record.upper_spacing = data.get('upper_spacing')
    medical_record.upper_spacing_mm = data.get('upper_spacing_mm')
    medical_record.lower_spacing = data.get('lower_spacing')
    medical_record.lower_spacing_mm = data.get('lower_spacing_mm')
    medical_record.molar_relationship_left = data.get('molar_relationship_left')
    medical_record.molar_relationship_right = data.get('molar_relationship_right')
    medical_record.canine_relationship_left = data.get('canine_relationship_left')
    medical_record.canine_relationship_right = data.get('canine_relationship_right')
    medical_record.occlusal_curve_depth = data.get('occlusal_curve_depth')
    medical_record.keratinized_gum = data.get('keratinized_gum')
    
    # 六、临床检查 - 口腔外检查
    medical_record.facial_examination = data.get('facial_examination')
    
    # 七、辅助检查
    medical_record.auxiliary_examination = data.get('auxiliary_examination')
    
    # 八、诊断
    medical_record.primary_diagnosis = data.get('primary_diagnosis')
    medical_record.secondary_diagnosis = data.get('secondary_diagnosis')
    
    # 九、治疗计划
    medical_record.treatment_goal = data.get('treatment_goal')
    medical_record.treatment_plan = data.get('treatment_plan')
    
    # ========== 原有字段：临床检查 - 口腔内检查 ==========
    # 1. 口腔一般情况
    medical_record.oral_hygiene = data.get('oral_hygiene')
    medical_record.periodontal = data.get('periodontal')
    medical_record.dental_caries = data.get('dental_caries')
    medical_record.retained_deciduous_teeth = data.get('retained_deciduous_teeth')
    medical_record.early_lost_teeth = data.get('early_lost_teeth')
    
    # 2. 𬌗类型
    medical_record.occlusion_type = data.get('occlusion_type')
    
    # 3. 磨牙关系
    medical_record.molar_relationship = data.get('molar_relationship')
    
    # 4. 前牙覆𬌗
    medical_record.anterior_overbite = data.get('anterior_overbite')
    medical_record.gingival_bite = data.get('gingival_bite')
    
    # 5. 前牙覆盖
    medical_record.anterior_overjet = data.get('anterior_overjet')
    medical_record.anterior_overjet_mm = data.get('anterior_overjet_mm')
    
    # 6. 前牙开𬌗
    medical_record.anterior_open_bite = data.get('anterior_open_bite')
    medical_record.anterior_open_bite_mm = data.get('anterior_open_bite_mm')
    
    # 7. 牙列拥挤
    medical_record.upper_crowding = data.get('upper_crowding')
    medical_record.upper_crowding_mm = data.get('upper_crowding_mm')
    medical_record.lower_crowding = data.get('lower_crowding')
    medical_record.lower_crowding_mm = data.get('lower_crowding_mm')
    
    # 8. 牙弓特征
    medical_record.arch_width = data.get('arch_width')
    medical_record.occlusal_curve = data.get('occlusal_curve')
    
    # 9. 错𬌗牙齿
    medical_record.crossbite = data.get('crossbite')
    medical_record.labial_buccal = data.get('labial_buccal')
    medical_record.lingual_palatal = data.get('lingual_palatal')
    medical_record.infraposition = data.get('infraposition')
    medical_record.supraposition = data.get('supraposition')
    medical_record.mandibular_retrusion = data.get('mandibular_retrusion')
    medical_record.open_bite = data.get('open_bite')
    medical_record.crowding = data.get('crowding')
    medical_record.scissors_bite = data.get('scissors_bite')
    medical_record.rotation = data.get('rotation')
    medical_record.inversion = data.get('inversion')
    medical_record.eversion = data.get('eversion')
    medical_record.supernumerary_teeth = data.get('supernumerary_teeth')
    medical_record.congenital_missing = data.get('congenital_missing')
    medical_record.hypoplasia = data.get('hypoplasia')
    
    # 10. 中线
    medical_record.upper_midline = data.get('upper_midline')
    medical_record.upper_midline_mm = data.get('upper_midline_mm')
    medical_record.lower_midline = data.get('lower_midline')
    medical_record.lower_midline_mm = data.get('lower_midline_mm')
    
    # 11. 其他
    medical_record.other_notes = data.get('other_notes')
    
    # 12. 颌体
    medical_record.maxilla = data.get('maxilla')
    medical_record.mandible = data.get('mandible')
    
    # 13. 齿槽座
    medical_record.upper_alveolar = data.get('upper_alveolar')
    medical_record.lower_alveolar = data.get('lower_alveolar')
    
    # 14. 面部
    medical_record.facial_symmetry = data.get('facial_symmetry')
    medical_record.facial_symmetry_mm = data.get('facial_symmetry_mm')
    medical_record.middle_third = data.get('middle_third')
    medical_record.lower_third = data.get('lower_third')
    medical_record.nasolabial_fold = data.get('nasolabial_fold')
    medical_record.lip_incompetence = data.get('lip_incompetence')
    medical_record.buccal_fossa = data.get('buccal_fossa')
    medical_record.joint_examination = data.get('joint_examination')
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>')
@login_required
def annotate_oral_image(patient_id, image_id):
    """口腔图片标注页面（新版）"""
    if not require_annotator():
        flash('仅标注人或管理员可标注', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    patient = Patient.query.get_or_404(patient_id)
    oral_image = OralImage.query.get_or_404(image_id)
    
    if oral_image.patient_id != patient_id:
        flash('图片不属于该病人', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    # 如果是面部图片，检查AI识别状态
    if oral_image.image_type == 'facial':
        if oral_image.ai_processing_status in ['processing', 'pending']:
            status_text = 'AI识别中' if oral_image.ai_processing_status == 'processing' else '等待AI识别'
            photo_type = '正面照' if oral_image.photo_type == 'frontal' else ('侧面照' if oral_image.photo_type == 'lateral' else '微笑照')
            flash(f'{photo_type}正在{status_text}，请等待识别完成后再进行标注', 'info')
            return redirect(url_for('main.view_patient', patient_id=patient_id))
        # 面部图片重定向到统一标注页面
        return redirect(url_for('main.annotate_facial_unified', patient_id=patient_id))
    else:
        # 口腔内图片重定向到统一标注页面
        return redirect(url_for('main.annotate_oral_unified', patient_id=patient_id))

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/old', methods=['GET'])
@login_required
def annotate_oral_image_old(patient_id, image_id):
    """口腔图片标注页面（旧版，兼容）"""
    if not require_annotator():
        flash('仅标注人或管理员可标注', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    patient = Patient.query.get_or_404(patient_id)
    oral_image = OralImage.query.get_or_404(image_id)
    
    if oral_image.patient_id != patient_id:
        flash('图片不属于该病人', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    return render_template('oral_image.html', patient=patient, oral_image=oral_image)

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations', methods=['GET'])
@login_required
def get_annotations(patient_id, image_id):
    """获取口腔图片标注数据（兼容旧版和新版格式）"""
    oral_image = OralImage.query.get_or_404(image_id)
    annotations = Annotation.query.filter_by(oral_image_id=image_id).all()
    
    # 兼容旧版和新版标注格式
    result = []
    for ann in annotations:
        ann_data = {
            'id': ann.id,
            'points': json.loads(ann.points) if ann.points else [],
            'color': ann.color,
            'notes': ann.notes
        }
        
        # 新版格式字段
        if ann.annotation_type:
            ann_data['annotation_type'] = ann.annotation_type
        if ann.tooth_position:
            ann_data['tooth_position'] = ann.tooth_position
        if ann.attributes:
            try:
                ann_data['attributes'] = json.loads(ann.attributes)
            except (json.JSONDecodeError, TypeError):
                ann_data['attributes'] = {}
        
        # 兼容旧格式（lesion_type字段）
        if hasattr(ann, 'lesion_type') and ann.lesion_type:
            ann_data['lesion_type'] = ann.lesion_type
        
        result.append(ann_data)
    
    return jsonify({
        'success': True,
        'annotations': result
    })

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations_v2', methods=['GET'])
@login_required
def get_oral_annotations(patient_id, image_id):
    """获取口腔图片标注数据（新版）"""
    oral_image = OralImage.query.get_or_404(image_id)
    annotations = Annotation.query.filter_by(oral_image_id=image_id).all()
    
    result = []
    for ann in annotations:
        ann_data = {
            'id': ann.id,
            'annotation_type': ann.annotation_type,
            'tooth_position': ann.tooth_position,
            'points': json.loads(ann.points) if ann.points else [],
            'color': ann.color,
            'attributes': json.loads(ann.attributes) if ann.attributes else {},
            'notes': ann.notes
        }
        result.append(ann_data)
    
    return jsonify({
        'success': True,
        'annotations': result
    })

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations', methods=['POST'])
@login_required
def save_annotations(patient_id, image_id):
    """保存口腔图片标注数据（旧版，兼容）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可保存图片标注'}), 403
    oral_image = OralImage.query.get_or_404(image_id)
    patient = oral_image.patient
    
    if oral_image.annotator_id and oral_image.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以保存'}), 403
    
    # 首次保存时分配标注者
    if not oral_image.annotator_id:
        oral_image.annotator_id = current_user.id
        patient.status = 'in_progress'
    
    data = request.json
    annotations_data = data.get('annotations', [])
    
    # 删除旧的标注
    Annotation.query.filter_by(oral_image_id=image_id).delete()
    
    # 保存新的标注（兼容旧格式）
    for ann_data in annotations_data:
        # 判断是新格式还是旧格式
        if 'annotation_type' in ann_data:
            # 新格式
            annotation = Annotation(
                oral_image_id=image_id,
                annotation_type=ann_data['annotation_type'],
                tooth_position=ann_data.get('tooth_position'),
                points=json.dumps(ann_data.get('points', [])),
                color=ann_data.get('color'),
                attributes=json.dumps(ann_data.get('attributes', {})),
                notes=ann_data.get('notes', '')
            )
        else:
            # 旧格式（lesion_type）
            annotation = Annotation(
                oral_image_id=image_id,
                annotation_type='tooth_disease',  # 默认为牙体疾病
                points=json.dumps(ann_data.get('points', [])),
                color=ann_data.get('color'),
                attributes=json.dumps({'lesion_type': ann_data.get('lesion_type', '')}),
                notes=ann_data.get('notes', '')
            )
        
        db.session.add(annotation)
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations_v2', methods=['POST'])
@login_required
def save_oral_annotations(patient_id, image_id):
    """保存口腔图片标注数据（新版）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可保存图片标注'}), 403
    
    oral_image = OralImage.query.get_or_404(image_id)
    patient = oral_image.patient
    
    if oral_image.annotator_id and oral_image.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以保存'}), 403
    
    # 首次保存时分配标注者
    if not oral_image.annotator_id:
        oral_image.annotator_id = current_user.id
        patient.status = 'in_progress'
    
    data = request.json
    annotations_data = data.get('annotations', [])
    
    # 删除旧的标注
    Annotation.query.filter_by(oral_image_id=image_id).delete()
    
    # 保存新的标注
    for ann_data in annotations_data:
        annotation = Annotation(
            oral_image_id=image_id,
            annotation_type=ann_data['annotation_type'],
            tooth_position=ann_data.get('tooth_position'),
            points=json.dumps(ann_data.get('points', [])),
            color=ann_data.get('color'),
            attributes=json.dumps(ann_data.get('attributes', {})),
            notes=ann_data.get('notes', '')
        )
        db.session.add(annotation)
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/facial_annotations', methods=['GET'])
@login_required
def get_facial_annotations(patient_id, image_id):
    """获取面部图片标注数据（兼容旧接口，从统一格式中提取）"""
    oral_image = OralImage.query.get_or_404(image_id)
    
    if oral_image.image_type != 'facial':
        return jsonify({'success': False, 'message': '不是面部图片'}), 400
    
    from app.models import FacialAnnotation
    # 使用patient_id查询（新模型结构）
    facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient_id).first()
    
    # 获取照片类型
    photo_type = oral_image.photo_type or 'frontal'
    
    if facial_annotation and facial_annotation.annotations_by_type:
        try:
            annotations_by_type = json.loads(facial_annotation.annotations_by_type)
            # 从统一标注中提取对应照片类型的数据
            photo_annotation = annotations_by_type.get(photo_type, {})
            
            return jsonify({
                'success': True,
                'annotation': {
                    'photo_type': photo_type,
                    'annotation_data': photo_annotation.get('annotation_data', {}),
                    'landmark_points': photo_annotation.get('landmark_points', []),
                    'measurements': photo_annotation.get('measurements', {}),
                    'notes': facial_annotation.notes or ''
                }
            })
        except Exception as e:
            print(f"[获取面部标注] JSON解析错误: {e}")
            # 如果解析失败，返回空数据
            pass
    
    # 没有找到标注数据，返回空数据
    return jsonify({
        'success': True,
        'annotation': {
            'photo_type': photo_type,
            'annotation_data': {},
            'landmark_points': [],
            'measurements': {},
            'notes': ''
        }
    })

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/facial_annotations', methods=['POST'])
@login_required
def save_facial_annotations(patient_id, image_id):
    """保存面部图片标注数据（兼容旧接口，转换为统一格式）"""
    try:
        if not require_annotator():
            return jsonify({'success': False, 'message': '仅标注人或管理员可保存面部标注'}), 403
        
        oral_image = OralImage.query.get_or_404(image_id)
        
        if oral_image.image_type != 'facial':
            return jsonify({'success': False, 'message': '不是面部图片'}), 400
        
        if oral_image.annotator_id and oral_image.annotator_id != current_user.id:
            return jsonify({'success': False, 'message': '只有标注者可以保存'}), 403
        
        # 首次保存时分配标注者
        if not oral_image.annotator_id:
            oral_image.annotator_id = current_user.id
            oral_image.patient.status = 'in_progress'
        
        data = request.json
        
        from app.models import FacialAnnotation
        # 使用patient_id查询（新模型结构）
        facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient_id).first()
        
        # 获取照片类型
        photo_type = oral_image.photo_type or 'frontal'
        
        if not facial_annotation:
            # 创建新的统一标注记录
            annotations_by_type = {
                'frontal': {'landmark_points': [], 'annotation_data': {}},
                'lateral': {'landmark_points': [], 'annotation_data': {}},
                'smile': {'landmark_points': [], 'annotation_data': {}}
            }
            
            # 将当前图片的标注数据添加到对应类型
            if photo_type in annotations_by_type:
                annotations_by_type[photo_type] = {
                    'landmark_points': data.get('landmark_points', []),
                    'annotation_data': data.get('annotation_data', {}),
                    'measurements': data.get('measurements', {})
                }
            
            facial_annotation = FacialAnnotation(
                patient_id=patient_id,
                annotations_by_type=json.dumps(annotations_by_type, ensure_ascii=False),
                notes=data.get('notes', '')
            )
            db.session.add(facial_annotation)
        else:
            # 更新现有标注记录中对应照片类型的数据
            try:
                annotations_by_type = json.loads(facial_annotation.annotations_by_type) if facial_annotation.annotations_by_type else {
                    'frontal': {'landmark_points': [], 'annotation_data': {}},
                    'lateral': {'landmark_points': [], 'annotation_data': {}},
                    'smile': {'landmark_points': [], 'annotation_data': {}}
                }
            except:
                annotations_by_type = {
                    'frontal': {'landmark_points': [], 'annotation_data': {}},
                    'lateral': {'landmark_points': [], 'annotation_data': {}},
                    'smile': {'landmark_points': [], 'annotation_data': {}}
                }
            
            # 更新对应照片类型的标注数据
            if photo_type in annotations_by_type:
                annotations_by_type[photo_type] = {
                    'landmark_points': data.get('landmark_points', []),
                    'annotation_data': data.get('annotation_data', {}),
                    'measurements': data.get('measurements', {})
                }
            
            facial_annotation.annotations_by_type = json.dumps(annotations_by_type, ensure_ascii=False)
            if 'notes' in data:
                facial_annotation.notes = data.get('notes', '')
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': '面部标注保存成功'})
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f"[面部标注保存] 错误: {type(e).__name__}: {str(e)}")
        print(f"[面部标注保存] 错误堆栈:\n{error_trace}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500

@main.route('/patient/<int:patient_id>/facial_annotation', methods=['GET'])
@login_required
def annotate_facial_unified(patient_id):
    """统一面部图片标注页面"""
    if not require_annotator():
        flash('仅标注人或管理员可标注', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    patient = Patient.query.get_or_404(patient_id)
    
    # 检查是否有面部图片
    facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
    if not facial_images:
        flash('该病人没有面部图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    return render_template('facial_annotation_unified.html', patient=patient)

@main.route('/patient/<int:patient_id>/facial_annotations_unified', methods=['GET'])
@login_required
def get_facial_annotations_unified(patient_id):
    """获取统一面部图片标注数据（使用新格式）"""
    try:
        from app.services.query_service import get_patient_by_id
        from app.services.annotation_service import get_facial_annotations
        
        patient = get_patient_by_id(patient_id)
        result = get_facial_annotations(patient)
        
        print(f"[API] 获取面部标注 - patient_id={patient_id}, result keys: {list(result.keys())}")
        
        # 返回数据（只使用新格式）
        annotations_by_image = result.get('annotations_by_image', {})
        print(f"[API] 返回数据，keys: {list(annotations_by_image.keys()) if isinstance(annotations_by_image, dict) else 'not dict'}")
        
        response_data = {
            'success': True,
            'annotations_by_image': annotations_by_image,
            'notes': result.get('notes', '')
        }
        
        return jsonify(response_data)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"[加载面部标注] 错误: {type(e).__name__}: {str(e)}")
        print(f"[加载面部标注] 错误堆栈:\n{error_trace}")
        return jsonify({
            'success': False,
            'message': f'加载失败: {str(e)}',
            'annotations_by_image': {},
            'notes': ''
        }), 500

@main.route('/patient/<int:patient_id>/facial_annotations_unified', methods=['POST'])
@login_required
def save_facial_annotations_unified(patient_id):
    """保存统一面部图片标注数据（使用新格式）"""
    try:
        if not require_annotator():
            return jsonify({'success': False, 'message': '仅标注人或管理员可保存面部标注'}), 403
        
        from app.services.query_service import get_patient_by_id
        from app.services.annotation_service import save_facial_annotations
        
        patient = get_patient_by_id(patient_id)
        
        # 检查是否有面部图片
        facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
        if not facial_images:
            return jsonify({'success': False, 'message': '该病人没有面部图片'}), 400
        
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '请求数据为空'}), 400
        
        # 只支持新格式（按图片ID）
        annotations_by_image = data.get('annotations_by_image', {})
        notes = data.get('notes', '')
        
        print(f"[保存面部标注API] 收到数据 - patient_id={patient_id}")
        print(f"[保存面部标注API] annotations_by_image keys: {list(annotations_by_image.keys()) if isinstance(annotations_by_image, dict) else 'not dict'}")
        print(f"[保存面部标注API] annotations_by_image内容预览: {str(annotations_by_image)[:300]}")
        
        # 检查是否为空（允许空数据，可能是用户清空了所有标注）
        if not annotations_by_image:
            print(f"[保存面部标注API] 警告：annotations_by_image为空！")
            # 仍然保存，可能是用户清空了所有标注
            annotations_by_image = {}
        
        success, message = save_facial_annotations(patient, 
                                                   annotations_by_image=annotations_by_image if annotations_by_image else None,
                                                   notes=notes)
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'message': message}), 500
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f"[面部标注保存] 错误: {type(e).__name__}: {str(e)}")
        print(f"[面部标注保存] 错误堆栈:\n{error_trace}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500

@main.route('/patient/<int:patient_id>/facial_annotation/auto_annotate', methods=['POST'])
@login_required
def auto_annotate_lateral(patient_id):
    """自动标注侧面照特征点（使用MMPose模型）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用自动标注'}), 403
    
    try:
        from app.services.query_service import get_patient_by_id
        from app.utils.mmpose_helper import predict_lateral_landmarks
        import os
        
        patient = get_patient_by_id(patient_id)
        
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400
        
        data = request.get_json()
        image_id = data.get('image_id')
        
        if not image_id:
            return jsonify({'success': False, 'message': '缺少image_id参数'}), 400
        
        # 查找图片
        oral_image = None
        for img in patient.oral_images:
            if str(img.id) == str(image_id) and img.image_type == 'facial':
                oral_image = img
                break
        
        if not oral_image:
            return jsonify({'success': False, 'message': '未找到指定的侧面照'}), 404
        
        if oral_image.photo_type != 'lateral':
            return jsonify({'success': False, 'message': '自动标注仅支持侧面照'}), 400
        
        # 获取图片绝对路径
        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        img_path = os.path.join(static_dir, oral_image.image_path)
        
        if not os.path.exists(img_path):
            return jsonify({'success': False, 'message': f'图片文件不存在: {img_path}'}), 404
        
        # 调用模型预测
        print(f'[自动标注] 开始预测图片: {img_path}')
        landmarks = predict_lateral_landmarks(img_path)
        
        if not landmarks:
            return jsonify({
                'success': False, 
                'message': '模型未能检测到特征点，请检查图片是否为侧面照或尝试手动标注'
            }), 400
        
        # 返回预测结果
        return jsonify({
            'success': True,
            'message': f'成功检测到 {len(landmarks)} 个特征点',
            'landmarks': landmarks
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f'[自动标注] 错误: {type(e).__name__}: {str(e)}')
        print(f'[自动标注] 错误堆栈:\n{error_trace}')
        return jsonify({
            'success': False,
            'message': f'自动标注失败: {str(e)}'
        }), 500

@main.route('/patient/<int:patient_id>/facial_annotation/auto_lip_contour', methods=['POST'])
@login_required
def auto_lip_contour(patient_id):
    """自动提取唇缘轮廓（使用InsightFace模型）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用自动标注'}), 403
    
    try:
        from app.services.query_service import get_patient_by_id
        from app.utils.insightface_helper import extract_lip_contours
        import os
        
        patient = get_patient_by_id(patient_id)
        
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400
        
        data = request.get_json()
        image_id = data.get('image_id')
        
        if not image_id:
            return jsonify({'success': False, 'message': '缺少image_id参数'}), 400
        
        # 查找图片
        oral_image = None
        for img in patient.oral_images:
            if str(img.id) == str(image_id) and img.image_type == 'facial':
                oral_image = img
                break
        
        if not oral_image:
            return jsonify({'success': False, 'message': '未找到指定的面部图片'}), 404
        
        # 只支持微笑照
        if oral_image.photo_type != 'smile':
            return jsonify({'success': False, 'message': '唇缘提取仅支持微笑照'}), 400
        
        # 获取图片绝对路径
        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        img_path = os.path.join(static_dir, oral_image.image_path)
        
        if not os.path.exists(img_path):
            return jsonify({'success': False, 'message': f'图片文件不存在: {img_path}'}), 404
        
        # 调用模型提取唇缘 + 牙部特征点
        print(f'[自动唇缘提取] 开始处理图片: {img_path}')
        lip_result = extract_lip_contours(img_path, smooth=True)
        from app.utils.mmpose_helper import predict_frontal_landmarks
        teeth_landmarks = predict_frontal_landmarks(img_path)
        teeth_landmarks = [pt for pt in teeth_landmarks if pt['name'].startswith('牙部特征点')]
        
        if not lip_result['success']:
            return jsonify({
                'success': False, 
                'message': lip_result.get('message', '模型未能检测到唇缘，请检查图片是否包含清晰的人脸')
            }), 400
        
        # 返回提取结果（只包含唇缘，不包含牙部特征点）
        return jsonify({
            'success': True,
            'message': lip_result.get('message', '成功提取唇缘轮廓'),
            'outer_lip': lip_result.get('outer_lip', []),
            'inner_lip': lip_result.get('inner_lip', []),
            'outer_lip_smooth': lip_result.get('outer_lip_smooth', []),
            'inner_lip_smooth': lip_result.get('inner_lip_smooth', []),
            'teeth_landmarks': teeth_landmarks
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f'[自动唇缘提取] 错误: {type(e).__name__}: {str(e)}')
        print(f'[自动唇缘提取] 错误堆栈:\n{error_trace}')
        return jsonify({
            'success': False,
            'message': f'自动提取失败: {str(e)}'
        }), 500


@main.route('/patient/<int:patient_id>/facial_annotation/auto_frontal', methods=['POST'])
@login_required
def auto_frontal_landmarks(patient_id):
    """自动标注正面照（左/右颧骨点 + 5个牙部特征点）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用自动标注'}), 403

    try:
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400

        from app.services.query_service import get_patient_by_id
        from app.utils.mmpose_helper import predict_frontal_landmarks
        import os

        patient = get_patient_by_id(patient_id)
        data = request.get_json()
        image_id = data.get('image_id')

        if not image_id:
            return jsonify({'success': False, 'message': '缺少image_id参数'}), 400

        oral_image = next((img for img in patient.oral_images
                           if str(img.id) == str(image_id) and img.image_type == 'facial'), None)

        if not oral_image:
            return jsonify({'success': False, 'message': '未找到指定的面部图片'}), 404

        if oral_image.photo_type != 'frontal':
            return jsonify({'success': False, 'message': '自动标注仅支持正面照'}), 400

        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        img_path = os.path.join(static_dir, oral_image.image_path)

        if not os.path.exists(img_path):
            return jsonify({'success': False, 'message': f'图片文件不存在: {img_path}'}), 404

        landmarks = predict_frontal_landmarks(img_path)
        if not landmarks:
            return jsonify({
                'success': False, 
                'message': '模型未能检测到特征点。可能原因：1) 图片不是正面照；2) 人脸检测置信度不足；3) 图片质量不佳。请检查图片或尝试手动标注。'
            }), 400

        cheek_landmarks = [pt for pt in landmarks if pt['name'] in ['左颧骨点', '右颧骨点']]
        if not cheek_landmarks:
            detected_names = [pt['name'] for pt in landmarks]
            return jsonify({
                'success': False, 
                'message': f'未检测到颧骨特征点。已检测到的特征点: {", ".join(detected_names)}。请手动标记颧骨点。'
            }), 400

        return jsonify({
            'success': True,
            'message': f'成功检测到 {len(cheek_landmarks)} 个正面特征点',
            'landmarks': cheek_landmarks
        })

    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f'[正面自动标注] 错误: {type(e).__name__}: {str(e)}')
        print(f'[正面自动标注] 错误堆栈:\n{error_trace}')
        return jsonify({
            'success': False,
            'message': f'自动标注失败: {str(e)}'
        }), 500


@main.route('/patient/<int:patient_id>/facial_annotation/auto_frontal_106', methods=['POST'])
@login_required
def auto_frontal_landmarks_106(patient_id):
    """使用106点模型自动标注正面照特征点"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用自动标注'}), 403

    try:
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400

        from app.services.query_service import get_patient_by_id
        from app.utils.insightface_helper import extract_frontal_landmarks_106
        import os

        patient = get_patient_by_id(patient_id)
        data = request.get_json()
        image_id = data.get('image_id')

        if not image_id:
            return jsonify({'success': False, 'message': '缺少image_id参数'}), 400

        oral_image = next((img for img in patient.oral_images
                           if str(img.id) == str(image_id) and img.image_type == 'facial'), None)

        if not oral_image:
            return jsonify({'success': False, 'message': '未找到指定的面部图片'}), 404

        if oral_image.photo_type != 'frontal':
            return jsonify({'success': False, 'message': '自动标注仅支持正面照'}), 400

        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        img_path = os.path.join(static_dir, oral_image.image_path)

        if not os.path.exists(img_path):
            return jsonify({'success': False, 'message': f'图片文件不存在: {img_path}'}), 404

        result = extract_frontal_landmarks_106(img_path)
        if not result['success']:
            return jsonify({
                'success': False,
                'message': result['message']
            }), 400

        return jsonify({
            'success': True,
            'message': result['message'],
            'landmarks': result['landmarks']
        })

    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f'[正面106点自动标注] 错误: {type(e).__name__}: {str(e)}')
        print(f'[正面106点自动标注] 错误堆栈:\n{error_trace}')
        return jsonify({
            'success': False,
            'message': f'自动标注失败: {str(e)}'
        }), 500

@main.route('/patient/<int:patient_id>/facial_annotation/visualize_landmarks', methods=['POST'])
@login_required
def visualize_landmarks(patient_id):
    """可视化106个关键点并标注索引（用于调试）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用此功能'}), 403
    
    try:
        from app.services.query_service import get_patient_by_id
        from app.utils.insightface_helper import visualize_all_landmarks
        import os
        from datetime import datetime
        
        patient = get_patient_by_id(patient_id)
        
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400
        
        data = request.get_json()
        image_id = data.get('image_id')
        
        if not image_id:
            return jsonify({'success': False, 'message': '缺少image_id参数'}), 400
        
        # 查找图片
        oral_image = None
        for img in patient.oral_images:
            if str(img.id) == str(image_id) and img.image_type == 'facial':
                oral_image = img
                break
        
        if not oral_image:
            return jsonify({'success': False, 'message': '未找到指定的面部图片'}), 404
        
        # 获取图片绝对路径
        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        img_path = os.path.join(static_dir, oral_image.image_path)
        
        if not os.path.exists(img_path):
            return jsonify({'success': False, 'message': f'图片文件不存在: {img_path}'}), 404
        
        # 生成输出路径
        output_dir = os.path.join(static_dir, 'debug_landmarks')
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f'landmarks_{image_id}_{timestamp}.jpg'
        output_path = os.path.join(output_dir, output_filename)
        
        # 可视化
        visualize_all_landmarks(img_path, output_path)
        
        # 返回图片URL
        output_url = f'/static/debug_landmarks/{output_filename}'
        
        return jsonify({
            'success': True,
            'message': '可视化完成',
            'image_url': output_url
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f'[可视化关键点] 错误: {type(e).__name__}: {str(e)}')
        print(f'[可视化关键点] 错误堆栈:\n{error_trace}')
        return jsonify({
            'success': False,
            'message': f'可视化失败: {str(e)}'
        }), 500

@main.route('/patient/<int:patient_id>/facial_annotation/complete', methods=['POST'])
@login_required
def complete_facial_annotations(patient_id):
    """完成面部图片标注（统一标注：完成时，该患者的所有面部图片都视为完成）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可完成标注'}), 403
    
    from app.services.annotation_service import complete_facial_annotations as complete_facial
    
    patient = Patient.query.get_or_404(patient_id)
    
    success, message = complete_facial(patient, current_user.id)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 403

@main.route('/patient/<int:patient_id>/oral_annotation', methods=['GET'])
@login_required
def annotate_oral_unified(patient_id):
    """统一口腔内图片标注页面（已迁移到annotation.py，直接调用新实现）"""
    # 直接调用新路由的实现，避免重定向循环
    from app.routes.annotation import annotate_oral_unified as new_annotate_oral_unified
    return new_annotate_oral_unified(patient_id)

@main.route('/patient/<int:patient_id>/delete', methods=['POST'])
@login_required
def delete_patient(patient_id):
    patient = Patient.query.get(patient_id)
    if not patient:
        return jsonify({'success': False, 'message': '病人不存在'}), 404
    
    # 只有上传者或管理员可以删除
    if patient.uploader_id != current_user.id and not current_user.is_admin():
        return jsonify({'success': False, 'message': '只有上传者或管理员可以删除'}), 403
    
    try:
        # 删除文件（在删除数据库记录之前）
        if patient.medical_record:
            # 删除所有病历图片文件（包括MedicalRecordImage）
            from app.models import MedicalRecordImage
            
            # 先删除MedicalRecordImage表中的记录对应的文件
            medical_images = MedicalRecordImage.query.filter_by(medical_record_id=patient.medical_record.id).all()
            for img in medical_images:
                img_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', img.image_path)
                if os.path.exists(img_path):
                    try:
                        os.remove(img_path)
                    except Exception as e:
                        print(f"[删除] 删除病历图片文件失败: {img_path}, {e}")
            
            # 删除主图片文件
            abs_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', patient.medical_record.image_path)
            if os.path.exists(abs_path):
                try:
                    os.remove(abs_path)
                except Exception as e:
                    print(f"[删除] 删除主病历图片失败: {abs_path}, {e}")
        
        # 删除口腔图片文件
        for oral_image in patient.oral_images:
            abs_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', oral_image.image_path)
            if os.path.exists(abs_path):
                try:
                    os.remove(abs_path)
                except Exception as e:
                    print(f"[删除] 删除口腔图片失败: {abs_path}, {e}")
        
        # 删除面部标注记录（在删除患者之前）
        from app.models import FacialAnnotation
        facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient_id).first()
        if facial_annotation:
            db.session.delete(facial_annotation)
            print(f"[删除] 已删除面部标注记录: id={facial_annotation.id}")
        
        # 删除数据库记录（级联删除会处理关联记录）
        # 先记录internal_record_id用于日志和验证
        deleted_record_id = patient.internal_record_id
        print(f"[删除] 准备删除病人记录：内部ID={patient_id}, 病历号='{deleted_record_id}'")
        
        db.session.delete(patient)
        db.session.commit()
        
        # 清除session缓存，确保后续查询能获取最新数据
        db.session.expire_all()
        
        # 验证删除是否成功
        verify_deleted = Patient.query.filter_by(internal_record_id=deleted_record_id).first()
        if verify_deleted:
            print(f"[删除] ⚠️ 警告：删除后仍能找到病历号='{deleted_record_id}'的记录！")
            print(f"[删除] 找到的记录ID: {verify_deleted.id}")
        else:
            print(f"[删除] ✅ 确认：病历号='{deleted_record_id}'已从数据库中删除")
        
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f"[删除] 删除失败: {str(e)}")
        print(f"[删除] 错误堆栈:\n{error_trace}")
        return jsonify({'success': False, 'message': f'删除失败: {str(e)}'}), 500

# ========== 审核相关 ==========

def require_reviewer():
    if not current_user.is_authenticated:
        return False
    return current_user.role in ('reviewer', 'admin')

def require_uploader():
    if not current_user.is_authenticated:
        return False
    return current_user.role in ('uploader', 'admin')

def require_annotator():
    if not current_user.is_authenticated:
        return False
    return current_user.role in ('annotator', 'admin')

@main.route('/review')
@login_required
def review_dashboard():
    if not require_reviewer():
        flash('只有审核人或管理员可以访问审核页面', 'danger')
        return redirect(url_for('main.index'))
    # 待审核的病历与图片（完成标注，且未审核或待审核状态；不包括已驳回的）
    from sqlalchemy import or_
    pending_records = (MedicalRecord.query
                       .filter(MedicalRecord.is_completed.is_(True))
                       .filter(or_(MedicalRecord.review_status.is_(None), MedicalRecord.review_status == 'pending'))
                       .all())
    pending_images = (OralImage.query
                      .filter(OralImage.is_completed.is_(True))
                      .filter(or_(OralImage.review_status.is_(None), OralImage.review_status == 'pending'))
                      .all())
    
    # 按患者分组待审核的口腔内图片
    from collections import defaultdict
    pending_intraoral_by_patient = defaultdict(list)
    pending_facial_by_patient = defaultdict(list)
    
    for img in pending_images:
        if img.image_type == 'intraoral':
            pending_intraoral_by_patient[img.patient_id].append(img)
        elif img.image_type == 'facial':
            pending_facial_by_patient[img.patient_id].append(img)
    
    # 已审核
    reviewed_records = (MedicalRecord.query
                        .filter(MedicalRecord.review_status == 'approved')
                        .order_by(MedicalRecord.reviewed_at.desc())
                        .limit(200)
                        .all())
    reviewed_images = (OralImage.query
                       .filter(OralImage.review_status == 'approved')
                       .order_by(OralImage.reviewed_at.desc())
                       .limit(200)
                       .all())
    return render_template('review.html',
                           pending_records=pending_records,
                           pending_images=pending_images,
                           pending_intraoral_by_patient=pending_intraoral_by_patient,
                           pending_facial_by_patient=pending_facial_by_patient,
                           reviewed_records=reviewed_records,
                           reviewed_images=reviewed_images)

@main.route('/medical_record/<int:patient_id>/review', methods=['POST'])
@login_required
def review_medical_record(patient_id):
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    record = MedicalRecord.query.filter_by(patient_id=patient_id).first_or_404()
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    if action not in ('approve', 'reject'):
        return jsonify({'success': False, 'message': '非法操作'}), 400
    record.review_status = 'approved' if action == 'approve' else 'rejected'
    record.reviewer_id = current_user.id
    record.reviewed_at = datetime.utcnow()
    record.review_notes = notes
    db.session.commit()
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(record.patient)
    return jsonify({'success': True, 'message': '审核已提交'})

@main.route('/oral_image/<int:image_id>/review', methods=['POST'])
@login_required
def review_oral_image(image_id):
    """审核单张口腔内图片（兼容旧接口）"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    image = OralImage.query.get_or_404(image_id)
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    if action not in ('approve', 'reject'):
        return jsonify({'success': False, 'message': '非法操作'}), 400
    image.review_status = 'approved' if action == 'approve' else 'rejected'
    image.reviewer_id = current_user.id
    image.reviewed_at = datetime.utcnow()
    image.review_notes = notes
    db.session.commit()
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(image.patient)
    return jsonify({'success': True, 'message': '审核已提交'})

@main.route('/patient/<int:patient_id>/oral_annotation/review', methods=['POST'])
@login_required
def review_oral_annotations_unified(patient_id):
    """统一审核口腔内图片标注"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    patient = Patient.query.get_or_404(patient_id)
    
    # 获取所有口腔内图片
    intraoral_images = [img for img in patient.oral_images if img.image_type == 'intraoral']
    if not intraoral_images:
        return jsonify({'success': False, 'message': '该病人没有口腔内图片'}), 400
    
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    if action not in ('approve', 'reject'):
        return jsonify({'success': False, 'message': '非法操作'}), 400
    
    # 统一审核所有口腔内图片
    reviewed_count = 0
    for image in intraoral_images:
        if image.is_completed:  # 只审核已完成标注的图片
            image.review_status = 'approved' if action == 'approve' else 'rejected'
            image.reviewer_id = current_user.id
            image.reviewed_at = datetime.utcnow()
            image.review_notes = notes
            reviewed_count += 1
    
    # 调试信息
    print(f"[统一审核口腔内-routes.py] 患者 {patient.id}: 总图片数={len(intraoral_images)}, 已完成标注数={sum(1 for img in intraoral_images if img.is_completed)}, 实际审核数={reviewed_count}")
    if reviewed_count > 0:
        for img in intraoral_images:
            if img.is_completed:
                print(f"  审核图片 {img.id}: review_status={img.review_status}, reviewed_at={img.reviewed_at}")
    
    db.session.commit()
    
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(patient)
    
    return jsonify({'success': True, 'message': f'已{"通过" if action == "approve" else "驳回"} {reviewed_count} 张口腔内图片的标注'})

@main.route('/patient/<int:patient_id>/facial_annotation/review', methods=['POST'])
@login_required
def review_facial_annotations_unified(patient_id):
    """统一审核面部图片标注"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    patient = Patient.query.get_or_404(patient_id)
    
    # 获取所有面部图片
    facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
    if not facial_images:
        return jsonify({'success': False, 'message': '该病人没有面部图片'}), 400
    
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    if action not in ('approve', 'reject'):
        return jsonify({'success': False, 'message': '非法操作'}), 400
    
    # 统一审核所有面部图片
    reviewed_count = 0
    for image in facial_images:
        if image.is_completed:  # 只审核已完成标注的图片
            image.review_status = 'approved' if action == 'approve' else 'rejected'
            image.reviewer_id = current_user.id
            image.reviewed_at = datetime.utcnow()
            image.review_notes = notes
            reviewed_count += 1
    
    # 调试信息
    print(f"[统一审核面部-routes.py] 患者 {patient.id}: 总图片数={len(facial_images)}, 已完成标注数={sum(1 for img in facial_images if img.is_completed)}, 实际审核数={reviewed_count}")
    if reviewed_count > 0:
        for img in facial_images:
            if img.is_completed:
                print(f"  审核图片 {img.id}: review_status={img.review_status}, reviewed_at={img.reviewed_at}")
    
    db.session.commit()
    
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(patient)
    
    return jsonify({'success': True, 'message': f'已{"通过" if action == "approve" else "驳回"} {reviewed_count} 张面部图片的标注'})



# 管理员功能
@main.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin():
        flash('需要管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    stats = {
        'total_users': User.query.count(),
        'total_patients': Patient.query.count(),
        'pending_patients': Patient.query.filter_by(status='pending').count(),
        'in_progress_patients': Patient.query.filter_by(status='in_progress').count(),
        'completed_patients': Patient.query.filter_by(status='completed').count(),
        'total_medical_records': MedicalRecord.query.count(),
        'total_oral_images': OralImage.query.count(),
        'total_annotations': Annotation.query.count(),
    }
    
    # 显示所有病人，按时间倒序
    all_patients = Patient.query.order_by(Patient.created_at.desc()).all()
    
    # 显示所有用户
    all_users = User.query.order_by(User.created_at.desc()).all()
    
    return render_template('admin_dashboard.html', stats=stats, all_patients=all_patients, all_users=all_users)


@main.route('/admin/user/<int:user_id>/statistics')
@login_required
def user_statistics(user_id):
    """查看用户详细统计数据"""
    if not current_user.is_admin():
        flash('需要管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    from app.services.admin_service import get_user_statistics
    stats = get_user_statistics(user_id)
    
    return render_template('user_statistics.html', stats=stats)


@main.route('/admin/user/<int:user_id>/role', methods=['POST'])
@login_required
def update_user_role(user_id):
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    user = User.query.get_or_404(user_id)
    
    # 不允许修改自己的角色
    if user.id == current_user.id:
        return jsonify({'success': False, 'message': '不能修改自己的角色'}), 403
    
    data = request.get_json()
    new_role = data.get('role')
    
    if new_role not in ['uploader', 'annotator', 'reviewer', 'admin']:
        return jsonify({'success': False, 'message': '无效的角色'}), 400
    
    user.role = new_role
    db.session.commit()
    
    return jsonify({'success': True, 'message': '角色更新成功'})

@main.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    user = User.query.get_or_404(user_id)
    
    # 不允许删除自己
    if user.id == current_user.id:
        return jsonify({'success': False, 'message': '不能删除自己的账号'}), 403
    
    try:
        db.session.delete(user)
        db.session.commit()
        return jsonify({'success': True, 'message': '用户删除成功'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'删除失败: {str(e)}'}), 500

@main.route('/admin/users/batch_delete', methods=['POST'])
@login_required
def batch_delete_users():
    """批量删除用户"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    data = request.get_json()
    user_ids = data.get('user_ids', [])
    
    if not user_ids:
        return jsonify({'success': False, 'message': '请选择要删除的用户'}), 400
    
    # 不允许删除自己
    if current_user.id in user_ids:
        return jsonify({'success': False, 'message': '不能删除自己的账号'}), 403
    
    deleted_count = 0
    errors = []
    
    try:
        for user_id in user_ids:
            user = User.query.get(user_id)
            if user:
                db.session.delete(user)
                deleted_count += 1
            else:
                errors.append(f'用户 #{user_id} 不存在')
        
        db.session.commit()
        message = f'成功删除 {deleted_count} 个用户'
        if errors:
            message += f'，{len(errors)} 个失败'
        
        return jsonify({
            'success': True,
            'message': message,
            'deleted_count': deleted_count,
            'errors': errors
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'批量删除失败: {str(e)}'}), 500

@main.route('/admin/patients/batch_delete', methods=['POST'])
@login_required
def batch_delete_patients():
    """批量删除病人"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    data = request.get_json()
    patient_ids = data.get('patient_ids', [])
    
    if not patient_ids:
        return jsonify({'success': False, 'message': '请选择要删除的病人'}), 400
    
    deleted_count = 0
    errors = []
    
    try:
        for patient_id in patient_ids:
            patient = Patient.query.get(patient_id)
            if patient:
                # 删除关联的图片文件
                for oral_image in patient.oral_images:
                    image_path = os.path.join(current_app.root_path, 'static', oral_image.image_path)
                    if os.path.exists(image_path):
                        try:
                            os.remove(image_path)
                        except Exception as e:
                            print(f'删除图片文件失败: {image_path}, {e}')
                
                # 删除病历图片文件
                if patient.medical_record:
                    # 使用 images 关系（MedicalRecordImage 通过 backref 定义）
                    for medical_image in patient.medical_record.images:
                        image_path = os.path.join(current_app.root_path, 'static', medical_image.image_path)
                        if os.path.exists(image_path):
                            try:
                                os.remove(image_path)
                            except Exception as e:
                                print(f'删除病历图片文件失败: {image_path}, {e}')
                    
                    # 也删除主图片路径（如果存在）
                    if patient.medical_record.image_path:
                        main_image_path = os.path.join(current_app.root_path, 'static', patient.medical_record.image_path)
                        if os.path.exists(main_image_path):
                            try:
                                os.remove(main_image_path)
                            except Exception as e:
                                print(f'删除主病历图片文件失败: {main_image_path}, {e}')
                
                db.session.delete(patient)
                deleted_count += 1
            else:
                errors.append(f'病人 #{patient_id} 不存在')
        
        db.session.commit()
        message = f'成功删除 {deleted_count} 个病人'
        if errors:
            message += f'，{len(errors)} 个失败'
        
        return jsonify({
            'success': True,
            'message': message,
            'deleted_count': deleted_count,
            'errors': errors
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'批量删除失败: {str(e)}'}), 500

@main.route('/admin/patients/batch_update_status', methods=['POST'])
@login_required
def batch_update_patient_status():
    """批量修改病人状态"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    data = request.get_json()
    patient_ids = data.get('patient_ids', [])
    new_status = data.get('status')
    
    if not patient_ids:
        return jsonify({'success': False, 'message': '请选择要修改的病人'}), 400
    
    if new_status not in ['pending', 'in_progress', 'completed']:
        return jsonify({'success': False, 'message': '无效的状态值'}), 400
    
    updated_count = 0
    errors = []
    
    try:
        for patient_id in patient_ids:
            patient = Patient.query.get(patient_id)
            if patient:
                patient.status = new_status
                updated_count += 1
            else:
                errors.append(f'病人 #{patient_id} 不存在')
        
        db.session.commit()
        message = f'成功修改 {updated_count} 个病人的状态为 {new_status}'
        if errors:
            message += f'，{len(errors)} 个失败'
        
        return jsonify({
            'success': True,
            'message': message,
            'updated_count': updated_count,
            'errors': errors
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'批量修改失败: {str(e)}'}), 500

@main.route('/admin/export', methods=['GET', 'POST'])
@login_required
def export_data():
    if not current_user.is_admin():
        flash('需要管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    from flask import send_file
    import zipfile
    from io import BytesIO
    import csv
    from datetime import datetime
    from sqlalchemy import and_
    
    # 获取用户选择的导出类型（默认为全部）
    if request.method == 'POST':
        export_types = request.form.getlist('export_types')
    else:
        # GET请求，默认导出所有类型
        export_types = ['medical_record', 'intraoral', 'facial', 'annotations', 'reports', 'images']
    
    # 如果没有选择任何类型，返回错误
    if not export_types:
        flash('请至少选择一种要导出的数据类型', 'warning')
        return redirect(url_for('main.admin_dashboard'))
    
    print(f"[导出] 用户选择的导出类型: {export_types}")
    
    # 只导出已审核通过的数据
    # 获取所有病人，但只导出病历和图片都已审核通过的病人
    all_patients = Patient.query.all()
    
    # 筛选出所有数据都已审核通过的病人
    approved_patients = []
    debug_info = []  # 调试信息
    
    for patient in all_patients:
        # 检查病历：如果有病历，必须已审核通过
        medical_approved = True
        if patient.medical_record:
            medical_approved = (patient.medical_record.is_completed and 
                              patient.medical_record.review_status == 'approved')
            if not medical_approved:
                debug_info.append(f"病人 {patient.id}: 病历未通过审核 (is_completed={patient.medical_record.is_completed}, review_status={patient.medical_record.review_status})")
        
        # 分离面部图片和口腔内图片
        facial_images = [img for img in patient.oral_images if (img.image_type or 'intraoral') == 'facial']
        intraoral_images = [img for img in patient.oral_images if (img.image_type or 'intraoral') != 'facial']
        
        # 检查面部图片：如果有面部图片，所有面部图片都必须已审核通过
        facial_images_approved = True
        if facial_images:
            for img in facial_images:
                if not (img.is_completed and img.review_status == 'approved'):
                    facial_images_approved = False
                    debug_info.append(f"病人 {patient.id}: 面部图片 {img.id} 未通过审核 (is_completed={img.is_completed}, review_status={img.review_status})")
                    break
        
        # 检查口腔内图片：如果有口腔内图片，所有口腔内图片都必须已审核通过
        intraoral_images_approved = True
        if intraoral_images:
            for img in intraoral_images:
                if not (img.is_completed and img.review_status == 'approved'):
                    intraoral_images_approved = False
                    debug_info.append(f"病人 {patient.id}: 口腔内图片 {img.id} 未通过审核 (is_completed={img.is_completed}, review_status={img.review_status})")
                    break
        
        # 只有当所有存在的数据都已审核通过时才导出
        # 病人必须有至少一种数据（病历、面部图片或口腔内图片）
        has_data = (patient.medical_record is not None or 
                   len(facial_images) > 0 or 
                   len(intraoral_images) > 0)
        
        if medical_approved and facial_images_approved and intraoral_images_approved and has_data:
            approved_patients.append(patient)
        elif has_data:
            # 有数据但未全部通过，记录原因
            reasons = []
            if patient.medical_record and not medical_approved:
                reasons.append("病历未通过")
            if facial_images and not facial_images_approved:
                reasons.append("面部图片未全部通过")
            if intraoral_images and not intraoral_images_approved:
                reasons.append("口腔内图片未全部通过")
            debug_info.append(f"病人 {patient.id} ({patient.internal_record_id or f'ID_{patient.id}'}): {', '.join(reasons)}")
    
    # 输出调试信息到日志
    if debug_info:
        print(f"[导出数据] 筛选结果: 总病人数={len(all_patients)}, 通过数={len(approved_patients)}")
        print(f"[导出数据] 未通过原因 (前10条):")
        for info in debug_info[:10]:
            print(f"  {info}")
    
    if len(approved_patients) == 0:
        flash('没有已审核通过的数据可导出', 'warning')
        # 如果有调试信息，在flash中显示一些提示
        if debug_info:
            flash(f'提示: 共检查了 {len(all_patients)} 个病人，但都没有完全通过审核。请检查日志了解详情。', 'info')
        return redirect(url_for('main.admin_dashboard'))
    
    # 创建ZIP文件
    memory_file = BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        # 创建报告文件（如果选择了）
        if 'reports' in export_types:
            csv_content = generate_csv_report(approved_patients)
            zf.writestr('annotation_report.csv', csv_content.encode('utf-8'))
            
            # 创建JSON文件
            json_content = generate_json_report(approved_patients, export_types=export_types)
            zf.writestr('annotation_data.json', json_content.encode('utf-8'))
        
        # 复制图片文件（只有当选择了"images"选项时才导出PNG图片文件）
        export_images = 'images' in export_types
        print(f"[导出] 是否导出图片文件: {export_images}")
        
        if export_images:
            # 获取项目根目录（static文件夹所在目录）
            # __file__ 是 app/routes/routes.py，需要向上3级到项目根目录
            basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            static_dir = os.path.join(basedir, 'static')
            print(f"[导出] 项目根目录: {basedir}")
            print(f"[导出] static目录: {static_dir}")
            
            for patient in approved_patients:
                patient_folder = f"patient_{patient.internal_record_id or patient.id}/"
                
                # 病历图片（支持多张）
                if patient.medical_record and 'medical_record' in export_types:
                    # 使用images关系获取所有病历图片
                    if patient.medical_record.images:
                        for idx, record_image in enumerate(sorted(patient.medical_record.images, key=lambda x: x.image_order)):
                            # image_path格式: uploads/medical_records/filename.png
                            img_path = os.path.join(static_dir, record_image.image_path)
                            if os.path.exists(img_path):
                                # 获取文件扩展名
                                ext = os.path.splitext(img_path)[1] or '.jpg'
                                zf.write(img_path, patient_folder + f'medical_record_{idx+1}{ext}')
                                print(f"[导出] 已添加病历图片: {img_path} -> {patient_folder}medical_record_{idx+1}{ext}")
                            else:
                                print(f"[导出] 警告: 病历图片不存在: {img_path}")
                    # 兼容旧数据：如果有image_path但没有images
                    elif patient.medical_record.image_path:
                        img_path = os.path.join(static_dir, patient.medical_record.image_path)
                        if os.path.exists(img_path):
                            ext = os.path.splitext(img_path)[1] or '.jpg'
                            zf.write(img_path, patient_folder + f'medical_record{ext}')
                            print(f"[导出] 已添加病历图片: {img_path} -> {patient_folder}medical_record{ext}")
                        else:
                            print(f"[导出] 警告: 病历图片不存在: {img_path}")
                
                # 口腔图片（包括口腔内和面部图片）
                for idx, oral_image in enumerate(patient.oral_images):
                    # 检查是否应该导出此图片
                    should_export_image = False
                    if oral_image.image_type == 'facial' and 'facial' in export_types:
                        should_export_image = True
                    elif (oral_image.image_type == 'intraoral' or oral_image.image_type is None) and 'intraoral' in export_types:
                        should_export_image = True
                    
                    if should_export_image:
                        # image_path格式: uploads/oral_images/filename.png 或 uploads/facial_images/filename.png
                        img_path = os.path.join(static_dir, oral_image.image_path)
                        if os.path.exists(img_path):
                            # 获取文件扩展名
                            ext = os.path.splitext(img_path)[1] or '.jpg'
                            # 根据图片类型命名
                            if oral_image.image_type == 'facial':
                                zf.write(img_path, patient_folder + f'facial_image_{idx+1}{ext}')
                                print(f"[导出] 已添加面部图片: {img_path} -> {patient_folder}facial_image_{idx+1}{ext}")
                            else:
                                zf.write(img_path, patient_folder + f'oral_image_{idx+1}{ext}')
                                print(f"[导出] 已添加口腔图片: {img_path} -> {patient_folder}oral_image_{idx+1}{ext}")
                        else:
                            print(f"[导出] 警告: 图片不存在: {img_path}")
        
        # 导出标注信息JSON文件（如果选择了annotations选项）
        if 'annotations' in export_types:
            from app.models import FacialAnnotation
            
            for patient in approved_patients:
                patient_folder = f"patient_{patient.internal_record_id or patient.id}/"
                
                # 导出面部标注（如果选择了facial类型）
                if 'facial' in export_types:
                    facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient.id).first()
                    if facial_annotation and facial_annotation.annotations_by_type:
                        try:
                            # annotations_by_type 实际存储的是 annotations_by_image（按图片ID组织）
                            all_annotations = json.loads(facial_annotation.annotations_by_type)
                            
                            # 按图片ID分别导出，每张图片只包含自己的特征点
                            facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
                            for idx, facial_image in enumerate(facial_images):
                                image_id_str = str(facial_image.id)
                                
                                # 只导出该图片的标注数据
                                if image_id_str in all_annotations:
                                    image_annotation = all_annotations[image_id_str]
                                    
                                    # 构建只包含该图片数据的导出结构
                                    export_data = {
                                        'image_id': facial_image.id,
                                        'image_path': facial_image.image_path,
                                        'photo_type': image_annotation.get('photo_type', facial_image.photo_type),
                                        'landmark_points': image_annotation.get('landmark_points', []),
                                        'annotation_data': image_annotation.get('annotation_data', {}),
                                        'measurements': image_annotation.get('measurements', {}),
                                        'lip_contours': image_annotation.get('lip_contours')
                                    }
                                    
                                    # 根据照片类型命名文件
                                    photo_type = export_data['photo_type'] or 'unknown'
                                    facial_json = json.dumps(export_data, ensure_ascii=False, indent=2)
                                    filename = f'facial_{photo_type}_{idx+1}_annotations.json'
                                    zf.writestr(patient_folder + filename, facial_json.encode('utf-8'))
                                    print(f"[导出] 已添加面部标注: {patient_folder}{filename} (图片ID: {facial_image.id})")
                            
                        except (json.JSONDecodeError, TypeError) as e:
                            print(f"[导出] 面部标注JSON解析失败 (patient_id: {patient.id}): {str(e)}")
                
                # 导出口腔内标注
                for idx, oral_image in enumerate(patient.oral_images):
                    # 检查是否应该导出此图片的标注
                    should_export_annotation = False
                    if oral_image.image_type == 'facial':
                        # 面部图片的标注已经在上面统一导出，这里跳过
                        continue
                    elif (oral_image.image_type == 'intraoral' or oral_image.image_type is None) and 'intraoral' in export_types:
                        should_export_annotation = True
                    
                    if should_export_annotation and oral_image.annotations:
                        annotations_list = []
                        for ann in oral_image.annotations:
                            ann_data = {
                                'annotation_type': ann.annotation_type,
                                'tooth_position': ann.tooth_position,
                                'color': ann.color,
                                'points': json.loads(ann.points) if ann.points else [],  # 点序列数组
                                'notes': ann.notes or ''
                            }
                            # 解析attributes JSON
                            draw_mode = None
                            if ann.attributes:
                                try:
                                    attrs = json.loads(ann.attributes)
                                    ann_data['attributes'] = attrs
                                    # 从attributes中提取drawMode作为顶级字段，方便识别
                                    if 'drawMode' in attrs:
                                        draw_mode = attrs['drawMode']
                                        ann_data['drawMode'] = draw_mode
                                except (json.JSONDecodeError, TypeError):
                                    ann_data['attributes'] = {}
                            else:
                                ann_data['attributes'] = {}
                            
                            # 确保drawMode字段存在（即使attributes中没有，也要根据points数量推断）
                            if 'drawMode' not in ann_data or not ann_data['drawMode']:
                                # 如果没有drawMode，根据points数量推断（多边形通常点数较少，曲线点数较多）
                                points = ann_data['points']
                                if points and len(points) > 10:
                                    ann_data['drawMode'] = 'freehand'  # 曲线
                                else:
                                    ann_data['drawMode'] = 'polygon'  # 多边形
                            
                            annotations_list.append(ann_data)
                        
                        annotations_json = json.dumps(annotations_list, ensure_ascii=False, indent=2)
                        zf.writestr(patient_folder + f'oral_image_{idx+1}_annotations.json', annotations_json.encode('utf-8'))
        
        # 导出多头分割Mask（如果选择了multilabel_masks选项）
        if 'multilabel_masks' in export_types:
            from app.utils.mask_utils import generate_multilabel_masks
            
            for patient in approved_patients:
                patient_folder = f"patient_{patient.internal_record_id or patient.id}/"
                
                for idx, oral_image in enumerate(patient.oral_images):
                    # 检查是否应该导出此图片的mask
                    should_export_mask = False
                    if oral_image.image_type == 'facial' and 'facial' in export_types:
                        should_export_mask = True
                    elif (oral_image.image_type == 'intraoral' or oral_image.image_type is None) and 'intraoral' in export_types:
                        should_export_mask = True
                    
                    if should_export_mask and oral_image.annotations:
                        # 准备标注数据
                        annotations_data = []
                        for ann in oral_image.annotations:
                            ann_data = {
                                'annotation_type': ann.annotation_type,
                                'color': ann.color,
                                'points': json.loads(ann.points) if ann.points else [],
                            }
                            # 解析attributes JSON
                            draw_mode = None
                            if ann.attributes:
                                try:
                                    attrs = json.loads(ann.attributes) if isinstance(ann.attributes, str) else ann.attributes
                                    ann_data['attributes'] = attrs
                                    # 从attributes中提取drawMode
                                    if 'drawMode' in attrs:
                                        draw_mode = attrs['drawMode']
                                        ann_data['drawMode'] = draw_mode
                                except (json.JSONDecodeError, TypeError):
                                    ann_data['attributes'] = {}
                            else:
                                ann_data['attributes'] = {}
                            
                            # 确保drawMode字段存在（即使attributes中没有，也要根据points数量推断）
                            if 'drawMode' not in ann_data or not ann_data['drawMode']:
                                # 如果没有drawMode，根据points数量推断（多边形通常点数较少，曲线点数较多）
                                points = ann_data['points']
                                if points and len(points) > 10:
                                    ann_data['drawMode'] = 'freehand'  # 曲线
                                else:
                                    ann_data['drawMode'] = 'polygon'  # 多边形
                            
                            annotations_data.append(ann_data)
                        
                        # 获取图片路径（使用与导出图片相同的逻辑）
                        # 获取项目根目录（static文件夹所在目录）
                        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
                        static_dir = os.path.join(basedir, 'static')
                        img_path = os.path.join(static_dir, oral_image.image_path)
                        
                        if os.path.exists(img_path) and annotations_data:
                            try:
                                # 生成多头mask
                                mask_result = generate_multilabel_masks(img_path, annotations_data, output_format='bytes')
                                
                                # 将mask添加到ZIP文件
                                for color_key, mask_bytes in mask_result['masks_by_color'].items():
                                    # 获取对应的标注类型和颜色用于命名
                                    category_name = 'unknown'
                                    color_hex = f'#{color_key}'
                                    for ann_data in annotations_data:
                                        if ann_data.get('color'):
                                            c = ann_data['color'].lstrip('#').upper()
                                            if len(c) == 3:
                                                c = ''.join([x*2 for x in c])
                                            if c == color_key:
                                                category_name = ann_data.get('annotation_type', 'unknown')
                                                color_hex = ann_data.get('color', f'#{color_key}')
                                                break
                                    
                                    # 清理文件名中的特殊字符
                                    safe_color = color_hex.replace('#', '')
                                    safe_category = category_name.replace('/', '_').replace('\\', '_')
                                    
                                    mask_filename = f'oral_image_{idx+1}_mask_{safe_category}_{safe_color}.png'
                                    mask_bytes.seek(0)
                                    zf.writestr(patient_folder + mask_filename, mask_bytes.read())
                                    print(f"[导出] 已添加多头mask: {patient_folder}{mask_filename}")
                                
                            except Exception as e:
                                print(f"[导出] 生成多头mask失败 (图片ID: {oral_image.id}): {str(e)}")
                                import traceback
                                print(f"[导出] 错误堆栈:\n{traceback.format_exc()}")
    
    memory_file.seek(0)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return send_file(
        memory_file,
        as_attachment=True,
        download_name=f'medical_annotations_{timestamp}.zip',
        mimetype='application/zip'
    )

def generate_csv_report(patients):
    """生成CSV报告"""
    output = StringIO()
    output.write('\ufeff')  # UTF-8 BOM
    
    writer = csv.writer(output)
    writer.writerow(['病人ID', '口腔图片数量', '标注数量', '上传者', '病历标注者', '病历审核状态', '创建时间'])
    
    for patient in patients:
        medical = patient.medical_record
        oral_count = len(patient.oral_images)
        annotation_count = sum(len(img.annotations) for img in patient.oral_images)
        annotator = medical.annotator.username if medical and medical.annotator else ''
        review_status = medical.review_status if medical else None
        
        writer.writerow([
            patient.internal_record_id or f"ID_{patient.id}",  # 使用病历号
            oral_count,
            annotation_count,
            patient.uploader.username,
            annotator,
            review_status or '未完成',
            patient.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    return output.getvalue()

def generate_json_report(patients, export_types=None):
    """生成JSON报告 - 自动化导出所有字段
    
    Args:
        patients: 患者列表
        export_types: 导出类型列表，如果为None则导出所有类型
    """
    from sqlalchemy import inspect
    from app.models import MedicalRecord, OralImage
    
    if export_types is None:
        export_types = ['medical_record', 'intraoral', 'facial', 'annotations', 'reports']
    
    data = []
    for patient in patients:
        patient_data = {
            'internal_record_id': patient.internal_record_id or f"ID_{patient.id}",  # 使用病历号
            'uploader': patient.uploader.username,
            'created_at': patient.created_at.isoformat(),
            'medical_record': None,
            'oral_images': []
        }
        
        if patient.medical_record and 'medical_record' in export_types:
            medical = patient.medical_record
            # 自动化导出所有字段
            medical_data = {}
            
            # 使用SQLAlchemy的inspect获取所有列
            mapper = inspect(MedicalRecord)
            for column in mapper.columns:
                column_name = column.key
                value = getattr(medical, column_name, None)
                
                # 处理日期时间类型
                if hasattr(value, 'isoformat'):
                    value = value.isoformat()
                
                # 跳过关系字段（这些字段需要特殊处理）
                if column_name in ['id', 'patient_id', 'annotator_id', 'reviewer_id']:
                    continue
                
                medical_data[column_name] = value
            
            # 处理关系字段（annotator, reviewer）
            medical_data['annotator'] = medical.annotator.username if medical.annotator else None
            medical_data['reviewer'] = medical.reviewer.username if medical.reviewer else None
            
            patient_data['medical_record'] = medical_data
        elif patient.medical_record:
            # 如果选择了导出病历但当前患者有病历，设置为None表示不导出
            patient_data['medical_record'] = None
        
        for oral_image in patient.oral_images:
            # 检查是否应该导出此图片
            should_export = False
            if oral_image.image_type == 'facial' and 'facial' in export_types:
                should_export = True
            elif (oral_image.image_type == 'intraoral' or oral_image.image_type is None) and 'intraoral' in export_types:
                should_export = True
            
            if not should_export:
                continue
            
            # 自动化导出所有字段
            oral_data = {}
            
            # 使用SQLAlchemy的inspect获取所有列
            mapper = inspect(OralImage)
            for column in mapper.columns:
                column_name = column.key
                value = getattr(oral_image, column_name, None)
                
                # 处理日期时间类型
                if hasattr(value, 'isoformat'):
                    value = value.isoformat()
                
                # 跳过关系字段（这些字段需要特殊处理）
                if column_name in ['id', 'patient_id', 'annotator_id', 'reviewer_id']:
                    continue
                
                oral_data[column_name] = value
            
            # 处理关系字段（annotator, reviewer）
            oral_data['annotator'] = oral_image.annotator.username if oral_image.annotator else None
            oral_data['reviewer'] = oral_image.reviewer.username if oral_image.reviewer else None
            
            # 处理标注信息（如果选择了导出标注）
            if 'annotations' in export_types:
                annotations_list = []
                for ann in oral_image.annotations:
                    ann_data = {
                        'annotation_type': ann.annotation_type,
                        'tooth_position': ann.tooth_position,
                        'color': ann.color,
                        'points': json.loads(ann.points) if ann.points else [],  # 点序列数组
                        'notes': ann.notes or ''
                    }
                    # 解析attributes JSON
                    draw_mode = None
                    if ann.attributes:
                        try:
                            attrs = json.loads(ann.attributes)
                            ann_data['attributes'] = attrs
                            # 从attributes中提取drawMode作为顶级字段，方便识别
                            if 'drawMode' in attrs:
                                draw_mode = attrs['drawMode']
                                ann_data['drawMode'] = draw_mode
                        except (json.JSONDecodeError, TypeError):
                            ann_data['attributes'] = {}
                    else:
                        ann_data['attributes'] = {}
                    
                    # 确保drawMode字段存在（即使attributes中没有，也要根据points数量推断）
                    if 'drawMode' not in ann_data or not ann_data['drawMode']:
                        # 如果没有drawMode，根据points数量推断（多边形通常点数较少，曲线点数较多）
                        points = ann_data['points']
                        if points and len(points) > 10:
                            ann_data['drawMode'] = 'freehand'  # 曲线
                        else:
                            ann_data['drawMode'] = 'polygon'  # 多边形
                    
                    annotations_list.append(ann_data)
                
                oral_data['annotations'] = annotations_list
            else:
                oral_data['annotations'] = []
            
            # 如果是面部图片，添加面部标注数据（只包含当前图片的标注）
            if oral_image.image_type == 'facial' and 'annotations' in export_types:
                from app.models import FacialAnnotation
                facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient.id).first()
                if facial_annotation and facial_annotation.annotations_by_type:
                    try:
                        # annotations_by_type 实际存储的是 annotations_by_image（按图片ID组织）
                        all_facial_data = json.loads(facial_annotation.annotations_by_type)
                        
                        # 只提取当前图片的标注数据
                        image_id_str = str(oral_image.id)
                        if image_id_str in all_facial_data:
                            # 只包含当前图片的标注数据
                            oral_data['facial_annotations'] = {
                                image_id_str: all_facial_data[image_id_str]
                            }
                        else:
                            # 当前图片没有标注数据
                            oral_data['facial_annotations'] = {}
                    except (json.JSONDecodeError, TypeError):
                        oral_data['facial_annotations'] = {}
                else:
                    oral_data['facial_annotations'] = {}
            
            patient_data['oral_images'].append(oral_data)
        
        data.append(patient_data)
    
    return json.dumps(data, ensure_ascii=False, indent=2)

@main.route('/patient/<int:patient_id>/medical_record/complete', methods=['POST'])
@login_required
def complete_medical_record(patient_id):
    """完成病历标注（重置审核状态，允许被驳回的标注重新提交）"""
    patient = Patient.query.get_or_404(patient_id)
    medical_record = patient.medical_record
    
    if not medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历'}), 404
    
    if medical_record.annotator_id and medical_record.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以完成标注'}), 403
    
    # 如果还没有标注者，设置为当前用户
    if not medical_record.annotator_id:
        medical_record.annotator_id = current_user.id
        patient.status = 'in_progress'
    
    # 标记病历标注完成并重置审核状态（允许被驳回的标注重新提交）
    medical_record.is_completed = True
    medical_record.review_status = 'pending'  # 重置为待审核状态
    medical_record.reviewer_id = None
    medical_record.reviewed_at = None
    medical_record.review_notes = None
    db.session.commit()
    
    # 检查是否所有标注都完成
    check_and_update_patient_status(patient)
    
    return jsonify({'success': True, 'message': '病历标注已完成并已重新提交审核'})

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/complete', methods=['POST'])
@login_required
def complete_oral_image(patient_id, image_id):
    """完成口腔图片标注（统一标注：完成一张时，该患者的所有口腔内图片都视为完成）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可完成图片标注'}), 403
    
    oral_image = OralImage.query.get_or_404(image_id)
    patient = oral_image.patient
    
    # 如果已有标注者，必须是当前用户；如果没有标注者，则设置为当前用户
    if oral_image.annotator_id and oral_image.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以完成标注'}), 403
    
    # 先保存当前图片的标注数据（如果请求中包含）
    data = request.json
    annotations_data = None
    if data and 'annotations' in data:
        annotations_data = data.get('annotations', [])
        
        # 删除旧的标注
        Annotation.query.filter_by(oral_image_id=image_id).delete()
        
        # 保存新的标注
        for ann_data in annotations_data:
            annotation = Annotation(
                oral_image_id=image_id,
                annotation_type=ann_data.get('annotation_type', 'tooth_position'),
                tooth_position=ann_data.get('tooth_position'),
                points=json.dumps(ann_data.get('points', [])) if ann_data.get('points') else None,
                color=ann_data.get('color'),
                attributes=json.dumps(ann_data.get('attributes', {}), ensure_ascii=False) if ann_data.get('attributes') else None,
                notes=ann_data.get('notes', '')
            )
            db.session.add(annotation)
    
    # 获取该患者的所有口腔内图片（统一标注）
    intraoral_images = [img for img in patient.oral_images if img.image_type == 'intraoral']
    
    # 统一完成所有口腔内图片的标注
    completed_count = 0
    for img in intraoral_images:
        # 如果还没有标注者，设置为当前用户
        if not img.annotator_id:
            img.annotator_id = current_user.id
        
        # 标记为完成并重置审核状态（允许被驳回的标注重新提交）
        if not img.is_completed:
            img.is_completed = True
            img.review_status = 'pending'  # 重置为待审核状态
            img.reviewer_id = None
            img.reviewed_at = None
            img.review_notes = None
            completed_count += 1
    
    # 更新患者状态
    if patient.status != 'in_progress' and patient.status != 'completed':
        patient.status = 'in_progress'
    
    db.session.commit()
    
    # 检查是否所有标注都完成
    check_and_update_patient_status(patient)
    
    return jsonify({'success': True, 'message': f'已完成 {len(intraoral_images)} 张口腔内图片的标注并已重新提交审核'})

# check_and_update_patient_status 函数已移至 app/services/patient_service.py


# Bug反馈功能
@main.route('/bug_report/submit', methods=['POST'])
@login_required
def submit_bug_report():
    """提交Bug反馈"""
    try:
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        page_url = request.form.get('page_url', '').strip()
        
        if not title or not description:
            return jsonify({'success': False, 'message': '标题和描述不能为空'}), 400
        
        # 处理截图上传
        screenshot_path = None
        if 'screenshot' in request.files:
            file = request.files['screenshot']
            if file and file.filename and allowed_file(file.filename):
                # 创建bug反馈截图目录
                bug_screenshots_dir = os.path.join(current_app.static_folder, 'uploads', 'bug_screenshots')
                os.makedirs(bug_screenshots_dir, exist_ok=True)
                
                # 生成唯一文件名
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{current_user.id}_{timestamp}_{secure_filename(file.filename)}"
                filepath = os.path.join(bug_screenshots_dir, filename)
                file.save(filepath)
                
                # 保存相对路径
                screenshot_path = f"uploads/bug_screenshots/{filename}"
        
        # 创建Bug反馈记录
        bug_report = BugReport(
            reporter_id=current_user.id,
            title=title,
            description=description,
            page_url=page_url,
            screenshot_path=screenshot_path,
            status='pending'
        )
        
        db.session.add(bug_report)
        db.session.commit()
        
        return jsonify({'success': True, 'message': '反馈提交成功'})
    except Exception as e:
        db.session.rollback()
        print(f"[Bug反馈] 提交失败: {e}")
        import traceback
        print(f"[Bug反馈] 错误堆栈:\n{traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'提交失败: {str(e)}'}), 500


@main.route('/admin/bug_reports')
@login_required
def bug_reports():
    """管理员查看Bug反馈列表"""
    if not current_user.is_admin():
        flash('需要管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    status_filter = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = BugReport.query.order_by(BugReport.created_at.desc())
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    bug_reports = pagination.items
    
    # 统计各状态数量
    stats = {
        'all': BugReport.query.count(),
        'pending': BugReport.query.filter_by(status='pending').count(),
        'processing': BugReport.query.filter_by(status='processing').count(),
        'resolved': BugReport.query.filter_by(status='resolved').count(),
        'closed': BugReport.query.filter_by(status='closed').count()
    }
    
    return render_template('bug_reports.html', 
                         bug_reports=bug_reports,
                         pagination=pagination,
                         status_filter=status_filter,
                         stats=stats)


@main.route('/admin/bug_report/<int:bug_id>/detail')
@login_required
def bug_report_detail(bug_id):
    """获取Bug反馈详情"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    bug_report = BugReport.query.get_or_404(bug_id)
    
    return jsonify({
        'success': True,
        'bug': {
            'id': bug_report.id,
            'title': bug_report.title,
            'description': bug_report.description,
            'page_url': bug_report.page_url,
            'screenshot_path': bug_report.screenshot_path,
            'status': bug_report.status,
            'admin_notes': bug_report.admin_notes,
            'reporter': bug_report.reporter.username,
            'created_at': bug_report.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    })


@main.route('/admin/bug_report/<int:bug_id>/update', methods=['POST'])
@login_required
def update_bug_report(bug_id):
    """更新Bug反馈状态"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    bug_report = BugReport.query.get_or_404(bug_id)
    
    try:
        status = request.json.get('status')
        admin_notes = request.json.get('admin_notes', '').strip()
        
        if status and status in ['pending', 'processing', 'resolved', 'closed']:
            bug_report.status = status
        
        if admin_notes:
            bug_report.admin_notes = admin_notes
        
        bug_report.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'success': True, 'message': '更新成功'})
    except Exception as e:
        db.session.rollback()
        print(f"[Bug反馈] 更新失败: {e}")
        return jsonify({'success': False, 'message': f'更新失败: {str(e)}'}), 500
