from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from app import db, login_manager
from app.models import User, Patient, MedicalRecord, OralImage, Annotation
import os
import json
import zipfile
from datetime import datetime
from io import BytesIO
import csv

main = Blueprint('main', __name__)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

# 管理员装饰器
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('需要管理员权限', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@main.route('/')
def index():
    if current_user.is_authenticated:
        return render_template('index.html')
    return redirect(url_for('main.login'))

# 登录注册路由（保持不变）
@main.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not all([username, email, password, confirm_password]):
            flash('所有字段都必须填写', 'danger')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('两次密码输入不一致', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return render_template('register.html')
        
        user = User(username=username, email=email, role='user')
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('main.login'))
    
    return render_template('register.html')

@main.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash(f'欢迎回来，{user.username}！', 'success')
            if user.is_admin():
                flash('您是管理员，拥有额外权限', 'info')
            next_page = request.args.get('next')
            return redirect(next_page if next_page else url_for('main.index'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('login.html')

@main.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('main.login'))

# 病人管理路由
@main.route('/patients')
@login_required
def patients():
    # 我上传的病人
    my_patients = Patient.query.filter_by(uploader_id=current_user.id).order_by(Patient.created_at.desc()).all()
    # 待标注的病人（有病历或图片待标注）
    pending_patients = Patient.query.filter_by(status='pending').order_by(Patient.created_at.desc()).all()
    # 我标注的病人
    my_annotated_patients = Patient.query.join(MedicalRecord).filter(
        MedicalRecord.annotator_id == current_user.id
    ).distinct().all()
    
    return render_template('patients.html', 
                         my_patients=my_patients,
                         pending_patients=pending_patients,
                         my_annotated_patients=my_annotated_patients)

@main.route('/patient/create', methods=['POST'])
@login_required
def create_patient():
    # 上传病人信息、病历图片和口腔图片
    patient_name = request.form.get('patient_name')
    patient_id = request.form.get('patient_id')
    age = request.form.get('age')
    gender = request.form.get('gender')
    
    if not patient_name:
        return jsonify({'success': False, 'message': '患者姓名必填'}), 400
    
    # 检查文件
    if 'medical_image' not in request.files or 'oral_images' not in request.files:
        return jsonify({'success': False, 'message': '必须同时上传病历图片和口腔图片'}), 400
    
    medical_file = request.files['medical_image']
    oral_files = request.files.getlist('oral_images')
    
    if medical_file.filename == '' or len(oral_files) == 0:
        return jsonify({'success': False, 'message': '文件不能为空'}), 400
    
    if not allowed_file(medical_file.filename):
        return jsonify({'success': False, 'message': '病历图片格式不支持'}), 400
    
    for oral_file in oral_files:
        if not allowed_file(oral_file.filename):
            return jsonify({'success': False, 'message': '口腔图片格式不支持'}), 400
    
    try:
        # 创建病人记录
        patient = Patient(
            patient_name=patient_name,
            patient_id=patient_id,
            age=int(age) if age else None,
            gender=gender,
            uploader_id=current_user.id,
            status='pending'
        )
        db.session.add(patient)
        db.session.flush()  # 获取patient.id
        
        # 保存病历图片
        import time
        medical_filename = secure_filename(medical_file.filename)
        medical_filename = f"{int(time.time())}_{medical_filename}"
        medical_path = os.path.join('uploads', 'medical_records', medical_filename)
        abs_medical_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', medical_path)
        medical_file.save(abs_medical_path)
        
        # 创建病历记录
        medical_record = MedicalRecord(
            patient_id=patient.id,
            image_path=medical_path
        )
        db.session.add(medical_record)
        
        # 保存口腔图片
        for oral_file in oral_files:
            oral_filename = secure_filename(oral_file.filename)
            oral_filename = f"{int(time.time())}_{oral_filename}"
            oral_path = os.path.join('uploads', 'oral_images', oral_filename)
            abs_oral_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', oral_path)
            oral_file.save(abs_oral_path)
            time.sleep(0.01)  # 避免文件名冲突
            
            oral_image = OralImage(
                patient_id=patient.id,
                image_path=oral_path
            )
            db.session.add(oral_image)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功添加病人 {patient_name}',
            'patient_id': patient.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'上传失败：{str(e)}'}), 500

@main.route('/patient/<int:patient_id>')
@login_required
def view_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    return render_template('patient_detail.html', patient=patient)

@main.route('/patient/<int:patient_id>/medical_record')
@login_required
def annotate_medical_record(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    if not patient.medical_record:
        flash('该病人没有病历图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    medical_record = patient.medical_record
    
    return render_template('medical_record.html', patient=patient, record=medical_record)

@main.route('/patient/<int:patient_id>/medical_record/save', methods=['POST'])
@login_required
def save_medical_record(patient_id):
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
    medical_record.open_lip_exposed_teeth = data.get('open_lip_exposed_teeth')
    medical_record.chin_position = data.get('chin_position')
    medical_record.three_stops_state = data.get('three_stops_state')
    medical_record.five_eyes_state = data.get('five_eyes_state')
    medical_record.lateral_profile = data.get('lateral_profile')
    medical_record.nasolabial_angle = data.get('nasolabial_angle')
    medical_record.upper_lip_protrusion = data.get('upper_lip_protrusion')
    medical_record.lower_lip_protrusion = data.get('lower_lip_protrusion')
    medical_record.chin_lip_groove = data.get('chin_lip_groove')
    medical_record.lateral_chin_position = data.get('lateral_chin_position')
    medical_record.mouth_corner_symmetry = data.get('mouth_corner_symmetry')
    medical_record.mandibular_angle_symmetry = data.get('mandibular_angle_symmetry')
    medical_record.zygomatic_arch_symmetry = data.get('zygomatic_arch_symmetry')
    medical_record.gummy_smile = data.get('gummy_smile')
    
    # 检查是否完成
    check_patient_completion(patient)
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>')
@login_required
def annotate_oral_image(patient_id, image_id):
    patient = Patient.query.get_or_404(patient_id)
    oral_image = OralImage.query.get_or_404(image_id)
    
    if oral_image.patient_id != patient_id:
        flash('图片不属于该病人', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    return render_template('oral_image.html', patient=patient, oral_image=oral_image)

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations', methods=['GET'])
@login_required
def get_annotations(patient_id, image_id):
    oral_image = OralImage.query.get_or_404(image_id)
    annotations = Annotation.query.filter_by(oral_image_id=image_id).all()
    return jsonify({
        'success': True,
        'annotations': [{
            'id': ann.id,
            'lesion_type': ann.lesion_type,
            'color': ann.color,
            'x': ann.x,
            'y': ann.y,
            'width': ann.width,
            'height': ann.height,
            'notes': ann.notes
        } for ann in annotations]
    })

@main.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations', methods=['POST'])
@login_required
def save_annotations(patient_id, image_id):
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
            lesion_type=ann_data['lesion_type'],
            color=ann_data['color'],
            x=ann_data['x'],
            y=ann_data['y'],
            width=ann_data['width'],
            height=ann_data['height'],
            notes=ann_data.get('notes', '')
        )
        db.session.add(annotation)
    
    # 检查是否完成
    check_patient_completion(patient)
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

def check_patient_completion(patient):
    """检查病人的所有标注是否完成"""
    # 检查病历是否标注（检查是否有任何字段被填写）
    medical_annotated = False
    if patient.medical_record and (
        patient.medical_record.open_lip_exposed_teeth or 
        patient.medical_record.chin_position or 
        patient.medical_record.three_stops_state or 
        patient.medical_record.five_eyes_state or 
        patient.medical_record.lateral_profile or 
        patient.medical_record.nasolabial_angle or 
        patient.medical_record.upper_lip_protrusion or 
        patient.medical_record.lower_lip_protrusion or 
        patient.medical_record.chin_lip_groove or 
        patient.medical_record.lateral_chin_position or 
        patient.medical_record.mouth_corner_symmetry or 
        patient.medical_record.mandibular_angle_symmetry or 
        patient.medical_record.zygomatic_arch_symmetry or 
        patient.medical_record.gummy_smile
    ):
        medical_annotated = True
    
    # 检查所有口腔图片是否都有标注
    oral_annotated = True
    for oral_image in patient.oral_images:
        if len(oral_image.annotations) == 0:
            oral_annotated = False
            break
    
    if medical_annotated and oral_annotated and len(patient.oral_images) > 0:
        patient.status = 'completed'
    elif patient.medical_record and patient.medical_record.annotator_id:
        patient.status = 'in_progress'

@main.route('/patient/<int:patient_id>/delete', methods=['POST'])
@login_required
def delete_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    
    # 只有上传者可以删除
    if patient.uploader_id != current_user.id:
        return jsonify({'success': False, 'message': '只有上传者可以删除'}), 403
    
    # 删除文件
    try:
        if patient.medical_record:
            abs_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', patient.medical_record.image_path)
            if os.path.exists(abs_path):
                os.remove(abs_path)
        
        for oral_image in patient.oral_images:
            abs_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', oral_image.image_path)
            if os.path.exists(abs_path):
                os.remove(abs_path)
    except:
        pass
    
    db.session.delete(patient)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '删除成功'})

# 管理员功能
@main.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    stats = {
        'total_users': User.query.count(),
        'total_patients': Patient.query.count(),
        'pending_patients': Patient.query.filter_by(status='pending').count(),
        'completed_patients': Patient.query.filter_by(status='completed').count(),
        'total_medical_records': MedicalRecord.query.count(),
        'total_oral_images': OralImage.query.count(),
        'total_annotations': Annotation.query.count(),
    }
    
    recent_patients = Patient.query.order_by(Patient.created_at.desc()).limit(10).all()
    
    return render_template('admin_dashboard.html', stats=stats, recent_patients=recent_patients)

@main.route('/admin/export')
@login_required
@admin_required
def export_data():
    """导出所有已标注的数据"""
    # 只导出已完成的病人数据
    patients = Patient.query.filter_by(status='completed').all()
    
    if len(patients) == 0:
        flash('没有已完成的标注数据可导出', 'warning')
        return redirect(url_for('main.admin_dashboard'))
    
    # 创建ZIP文件
    memory_file = BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        # 创建CSV文件
        csv_content = generate_csv_report(patients)
        zf.writestr('annotation_report.csv', csv_content)
        
        # 创建JSON文件
        json_content = generate_json_report(patients)
        zf.writestr('annotation_data.json', json_content)
        
        # 复制图片文件
        for patient in patients:
            patient_folder = f"patient_{patient.id}_{patient.patient_name}/"
            
            # 病历图片
            if patient.medical_record:
                img_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', patient.medical_record.image_path)
                if os.path.exists(img_path):
                    zf.write(img_path, patient_folder + 'medical_record.jpg')
            
            # 口腔图片
            for idx, oral_image in enumerate(patient.oral_images):
                img_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', oral_image.image_path)
                if os.path.exists(img_path):
                    zf.write(img_path, patient_folder + f'oral_image_{idx+1}.jpg')
                
                # 标注信息
                if oral_image.annotations:
                    annotations_json = json.dumps([{
                        'lesion_type': ann.lesion_type,
                        'color': ann.color,
                        'x': ann.x,
                        'y': ann.y,
                        'width': ann.width,
                        'height': ann.height,
                        'notes': ann.notes
                    } for ann in oral_image.annotations], ensure_ascii=False, indent=2)
                    zf.writestr(patient_folder + f'oral_image_{idx+1}_annotations.json', annotations_json)
    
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
    output = BytesIO()
    output.write('\ufeff'.encode('utf-8'))  # UTF-8 BOM
    
    writer = csv.writer(output)
    writer.writerow(['病人ID', '开唇漏齿', '颏部位置', '三停状态', '五眼状态', '侧面型', '鼻唇角', '上唇凸度', '下唇凸度', '颏唇沟', '侧面颏部位置', '口角对称性', '下颌角对称性', '髋弓对称性', '露龈微笑', '口腔图片数量', '标注数量', '上传者', '标注者', '创建时间'])
    
    for patient in patients:
        medical = patient.medical_record
        oral_count = len(patient.oral_images)
        annotation_count = sum(len(img.annotations) for img in patient.oral_images)
        annotator = medical.annotator.username if medical and medical.annotator else ''
        
        writer.writerow([
            patient.id,
            medical.open_lip_exposed_teeth or '' if medical else '',
            medical.chin_position or '' if medical else '',
            medical.three_stops_state or '' if medical else '',
            medical.five_eyes_state or '' if medical else '',
            medical.lateral_profile or '' if medical else '',
            medical.nasolabial_angle or '' if medical else '',
            medical.upper_lip_protrusion or '' if medical else '',
            medical.lower_lip_protrusion or '' if medical else '',
            medical.chin_lip_groove or '' if medical else '',
            medical.lateral_chin_position or '' if medical else '',
            medical.mouth_corner_symmetry or '' if medical else '',
            medical.mandibular_angle_symmetry or '' if medical else '',
            medical.zygomatic_arch_symmetry or '' if medical else '',
            medical.gummy_smile or '' if medical else '',
            oral_count,
            annotation_count,
            patient.uploader.username,
            annotator,
            patient.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    return output.getvalue().decode('utf-8')

def generate_json_report(patients):
    """生成JSON报告"""
    data = []
    for patient in patients:
        patient_data = {
            'patient_id': patient.id,
            'patient_name': patient.patient_name,
            'patient_record_id': patient.patient_id,
            'age': patient.age,
            'gender': patient.gender,
            'uploader': patient.uploader.username,
            'created_at': patient.created_at.isoformat(),
            'medical_record': None,
            'oral_images': []
        }
        
        if patient.medical_record:
            medical = patient.medical_record
            patient_data['medical_record'] = {
                'open_lip_exposed_teeth': medical.open_lip_exposed_teeth,
                'chin_position': medical.chin_position,
                'three_stops_state': medical.three_stops_state,
                'five_eyes_state': medical.five_eyes_state,
                'lateral_profile': medical.lateral_profile,
                'nasolabial_angle': medical.nasolabial_angle,
                'upper_lip_protrusion': medical.upper_lip_protrusion,
                'lower_lip_protrusion': medical.lower_lip_protrusion,
                'chin_lip_groove': medical.chin_lip_groove,
                'lateral_chin_position': medical.lateral_chin_position,
                'mouth_corner_symmetry': medical.mouth_corner_symmetry,
                'mandibular_angle_symmetry': medical.mandibular_angle_symmetry,
                'zygomatic_arch_symmetry': medical.zygomatic_arch_symmetry,
                'gummy_smile': medical.gummy_smile,
                'annotator': medical.annotator.username if medical.annotator else None
            }
        
        for oral_image in patient.oral_images:
            oral_data = {
                'image_id': oral_image.id,
                'annotator': oral_image.annotator.username if oral_image.annotator else None,
                'annotations': [{
                    'lesion_type': ann.lesion_type,
                    'color': ann.color,
                    'x': ann.x,
                    'y': ann.y,
                    'width': ann.width,
                    'height': ann.height,
                    'notes': ann.notes
                } for ann in oral_image.annotations]
            }
            patient_data['oral_images'].append(oral_data)
        
        data.append(patient_data)
    
    return json.dumps(data, ensure_ascii=False, indent=2)

