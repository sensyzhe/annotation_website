from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from app import db, login_manager
from app.models import User, MedicalRecord, OralImage, Annotation
import os
import json

main = Blueprint('main', __name__)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

@main.route('/')
def index():
    if current_user.is_authenticated:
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
        
        if not all([username, password, confirm_password]):
            flash('所有字段都必须填写', 'danger')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('两次密码输入不一致', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return render_template('register.html')
        
        user = User(username=username, role='user')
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
            flash('登录成功！', 'success')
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

# 病历标注相关路由

# 病人管理路由
@main.route('/patients')
@login_required
def patients():
    # 我上传的病人
    my_patients = Patient.query.filter_by(uploader_id=current_user.id).order_by(Patient.created_at.desc()).all()
    
    # 待标注的病历（annotator_id为None）
    pending_medical_records = MedicalRecord.query.filter(
        MedicalRecord.annotator_id.is_(None)
    ).order_by(MedicalRecord.created_at.desc()).all()
    
    # 待标注的口腔图片（annotator_id为None）
    pending_oral_images = OralImage.query.filter(
        OralImage.annotator_id.is_(None)
    ).order_by(OralImage.created_at.desc()).all()
    
    # 我标注的病历
    my_medical_records = MedicalRecord.query.filter_by(
        annotator_id=current_user.id
    ).order_by(MedicalRecord.updated_at.desc()).all()
    
    # 我标注的口腔图片
    my_oral_images = OralImage.query.filter_by(
        annotator_id=current_user.id
    ).order_by(OralImage.updated_at.desc()).all()
    
    my_annotated_count = len(my_medical_records) + len(my_oral_images)
    
    return render_template('patients.html', 
                         my_patients=my_patients,
                         pending_medical_records=pending_medical_records,
                         pending_oral_images=pending_oral_images,
                         my_medical_records=my_medical_records,
                         my_oral_images=my_oral_images,
                         my_annotated_count=my_annotated_count)

@main.route('/patient/create', methods=['POST'])
@login_required
def create_patient():
    # 上传病历图片和口腔图片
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
            'message': f'成功添加病人 #{patient.id}',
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
    
    # 如果没有标注者，分配给当前用户
    if not medical_record.annotator_id:
        medical_record.annotator_id = current_user.id
        patient.status = 'in_progress'
        db.session.commit()
        flash('已开始标注病历', 'info')
    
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
    
    data = request.json
    medical_record.diagnosis = data.get('diagnosis')
    medical_record.chief_complaint = data.get('chief_complaint')
    medical_record.present_illness = data.get('present_illness')
    medical_record.past_history = data.get('past_history')
    medical_record.treatment_plan = data.get('treatment_plan')
    medical_record.medications = data.get('medications')
    medical_record.notes = data.get('notes')
    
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
    
    # 如果没有标注者，分配给当前用户
    if not oral_image.annotator_id:
        oral_image.annotator_id = current_user.id
        patient.status = 'in_progress'
        db.session.commit()
        flash('已开始标注图片', 'info')
    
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
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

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



@main.route('/medical_records')
@login_required
def medical_records():
    # 显示我上传的病历
    my_uploads = MedicalRecord.query.filter_by(uploader_id=current_user.id).order_by(MedicalRecord.created_at.desc()).all()
    # 显示我标注的病历
    my_annotations = MedicalRecord.query.filter_by(annotator_id=current_user.id).order_by(MedicalRecord.updated_at.desc()).all()
    # 待标注的病历
    pending_records = MedicalRecord.query.filter_by(status='pending').order_by(MedicalRecord.created_at.desc()).all()
    
    return render_template('medical_records.html', 
                         my_uploads=my_uploads,
                         my_annotations=my_annotations,
                         pending_records=pending_records)

@main.route('/medical_record/upload', methods=['POST'])
@login_required
def upload_medical_record():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '没有文件'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        # 添加时间戳避免文件名冲突
        import time
        filename = f"{int(time.time())}_{filename}"
        # 相对于static目录的路径（用于数据库存储和url_for）
        relative_path = os.path.join('uploads', 'medical_records', filename)
        # 绝对路径（用于文件保存）
        abs_filepath = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', relative_path)
        file.save(abs_filepath)
        
        record = MedicalRecord(uploader_id=current_user.id, image_path=relative_path, status='pending')
        db.session.add(record)
        db.session.commit()
        
        return jsonify({'success': True, 'record_id': record.id, 'message': '上传成功，等待标注'})
    
    return jsonify({'success': False, 'message': '文件格式不支持'}), 400

@main.route('/medical_record/<int:record_id>')
@login_required
def view_medical_record(record_id):
    record = MedicalRecord.query.get_or_404(record_id)
    
    # 如果是待标注状态且没有标注者，分配给当前用户
    if record.status == 'pending' and record.annotator_id is None:
        record.annotator_id = current_user.id
        record.status = 'in_progress'
        db.session.commit()
        flash(f'已开始标注病历 #{record.id}', 'info')
    
    # 检查权限：上传者或标注者可以查看
    if record.uploader_id != current_user.id and record.annotator_id != current_user.id:
        flash('无权访问此记录', 'danger')
        return redirect(url_for('main.medical_records'))
    
    return render_template('medical_record.html', record=record)

@main.route('/medical_record/<int:record_id>/save', methods=['POST'])
@login_required
def save_medical_record(record_id):
    record = MedicalRecord.query.get_or_404(record_id)
    
    # 只有标注者可以保存标注信息
    if record.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以保存标注信息'}), 403
    
    data = request.json
    record.patient_name = data.get('patient_name')
    record.patient_id = data.get('patient_id')
    record.age = data.get('age')
    record.gender = data.get('gender')
    record.diagnosis = data.get('diagnosis')
    record.chief_complaint = data.get('chief_complaint')
    record.present_illness = data.get('present_illness')
    record.past_history = data.get('past_history')
    record.treatment_plan = data.get('treatment_plan')
    record.medications = data.get('medications')
    record.notes = data.get('notes')
    
    # 如果标注了至少一个字段，标记为已完成
    if any([data.get('patient_name'), data.get('diagnosis'), data.get('chief_complaint')]):
        record.status = 'completed'
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

@main.route('/medical_record/<int:record_id>/delete', methods=['POST'])
@login_required
def delete_medical_record(record_id):
    record = MedicalRecord.query.get_or_404(record_id)
    # 只有上传者可以删除
    if record.uploader_id != current_user.id:
        return jsonify({'success': False, 'message': '只有上传者可以删除'}), 403
    
    # 删除文件
    try:
        abs_filepath = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', record.image_path)
        if os.path.exists(abs_filepath):
            os.remove(abs_filepath)
    except:
        pass
    
    db.session.delete(record)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '删除成功'})

# 口腔图片标注相关路由
@main.route('/oral_images')
@login_required
def oral_images():
    # 显示我上传的图片
    my_uploads = OralImage.query.filter_by(uploader_id=current_user.id).order_by(OralImage.created_at.desc()).all()
    # 显示我标注的图片
    my_annotations = OralImage.query.filter_by(annotator_id=current_user.id).order_by(OralImage.updated_at.desc()).all()
    # 待标注的图片
    pending_images = OralImage.query.filter_by(status='pending').order_by(OralImage.created_at.desc()).all()
    
    return render_template('oral_images.html', 
                         my_uploads=my_uploads,
                         my_annotations=my_annotations,
                         pending_images=pending_images)

@main.route('/oral_image/upload', methods=['POST'])
@login_required
def upload_oral_image():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '没有文件'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        import time
        filename = f"{int(time.time())}_{filename}"
        # 相对于static目录的路径（用于数据库存储和url_for）
        relative_path = os.path.join('uploads', 'oral_images', filename)
        # 绝对路径（用于文件保存）
        abs_filepath = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', relative_path)
        file.save(abs_filepath)
        
        oral_image = OralImage(uploader_id=current_user.id, image_path=relative_path, status='pending')
        db.session.add(oral_image)
        db.session.commit()
        
        return jsonify({'success': True, 'image_id': oral_image.id, 'message': '上传成功，等待标注'})
    
    return jsonify({'success': False, 'message': '文件格式不支持'}), 400

@main.route('/oral_image/<int:image_id>')
@login_required
def view_oral_image(image_id):
    oral_image = OralImage.query.get_or_404(image_id)
    
    # 如果是待标注状态且没有标注者，分配给当前用户
    if oral_image.status == 'pending' and oral_image.annotator_id is None:
        oral_image.annotator_id = current_user.id
        oral_image.status = 'in_progress'
        db.session.commit()
        flash(f'已开始标注图片 #{oral_image.id}', 'info')
    
    # 检查权限：上传者或标注者可以查看
    if oral_image.uploader_id != current_user.id and oral_image.annotator_id != current_user.id:
        flash('无权访问此图片', 'danger')
        return redirect(url_for('main.oral_images'))
    
    return render_template('oral_image.html', oral_image=oral_image)

@main.route('/oral_image/<int:image_id>/annotations', methods=['GET'])
@login_required
def get_annotations(image_id):
    oral_image = OralImage.query.get_or_404(image_id)
    # 上传者或标注者可以查看
    if oral_image.uploader_id != current_user.id and oral_image.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '无权访问'}), 403
    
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

@main.route('/oral_image/<int:image_id>/annotations', methods=['POST'])
@login_required
def save_annotations(image_id):
    oral_image = OralImage.query.get_or_404(image_id)
    # 只有标注者可以保存标注信息
    if oral_image.annotator_id != current_user.id:
        return jsonify({'success': False, 'message': '只有标注者可以保存标注信息'}), 403
    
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
    
    # 如果有标注，标记为已完成
    if annotations_data:
        oral_image.status = 'completed'
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': '保存成功'})

@main.route('/oral_image/<int:image_id>/delete', methods=['POST'])
@login_required
def delete_oral_image(image_id):
    oral_image = OralImage.query.get_or_404(image_id)
    # 只有上传者可以删除
    if oral_image.uploader_id != current_user.id:
        return jsonify({'success': False, 'message': '只有上传者可以删除'}), 403
    
    # 删除文件
    try:
        abs_filepath = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', oral_image.image_path)
        if os.path.exists(abs_filepath):
            os.remove(abs_filepath)
    except:
        pass
    
    db.session.delete(oral_image)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '删除成功'})

