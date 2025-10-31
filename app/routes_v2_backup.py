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
        
        user = User(username=username, email=email)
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

