"""管理员相关路由"""
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app import db
from app.models import OralImage, Patient, MedicalRecord, MedicalRecordImage, TestSample
from app.services.facial_ai_service import auto_process_facial_image
import json
import os
import shutil
import uuid
from datetime import datetime

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/process_pending_facial_images', methods=['POST'])
@login_required
def process_pending_facial_images():
    """处理pending状态的面部图片（管理员功能）"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': '仅管理员可访问'}), 403
    
    try:
        # 查询所有pending状态的面部图片
        pending_images = OralImage.query.filter(
            OralImage.image_type == 'facial',
            OralImage.ai_processing_status == 'pending'
        ).limit(10).all()  # 每次最多处理10张
        
        if not pending_images:
            return jsonify({
                'success': True,
                'message': '没有需要处理的图片',
                'processed': 0
            })
        
        success_count = 0
        fail_count = 0
        
        for img in pending_images:
            try:
                result = auto_process_facial_image(img.id)
                if result:
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f'[处理pending图片] 图片 {img.id} 处理失败: {str(e)}')
                fail_count += 1
        
        return jsonify({
            'success': True,
            'message': f'处理完成：成功 {success_count} 张，失败 {fail_count} 张',
            'processed': len(pending_images),
            'success': success_count,
            'failed': fail_count
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'处理失败: {str(e)}'
        }), 500


@admin_bp.route('/test_sample/save', methods=['POST'])
@login_required
def save_test_sample():
    """保存测试样例（管理员功能）"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': '仅管理员可访问'}), 403
    
    try:
        data = request.get_json()
        patient_id = data.get('patient_id')
        name = data.get('name', '').strip()
        description = data.get('description', '').strip()
        
        if not patient_id:
            return jsonify({'success': False, 'message': '缺少patient_id参数'}), 400
        
        if not name:
            return jsonify({'success': False, 'message': '请输入测试样例名称'}), 400
        
        # 获取病人数据
        patient = Patient.query.get(patient_id)
        if not patient:
            return jsonify({'success': False, 'message': '病人不存在'}), 404
        
        # 检查病人是否有未标注的数据（至少应该有图片）
        if not patient.oral_images and not patient.medical_record:
            return jsonify({'success': False, 'message': '该病人没有可保存的数据'}), 400
        
        # 收集病人基本信息
        patient_data = {
            'hospital_name': patient.hospital_name,
            'doctor_name': patient.doctor_name,
            'patient_name': patient.patient_name,
            'gender': patient.gender,
            'age': patient.age,
            'birth_date': patient.birth_date,
            'ethnicity': patient.ethnicity,
            'occupation': patient.occupation,
            'phone': patient.phone,
            'address': patient.address,
            'visit_date': patient.visit_date
        }
        
        # 收集图片路径
        image_paths = {
            'medical_records': [],
            'facial_frontal': [],
            'facial_lateral': [],
            'facial_smile': [],
            'intraoral': []
        }
        
        # 收集病历图片
        if patient.medical_record:
            for img in patient.medical_record.images:
                image_paths['medical_records'].append(img.image_path)
        
        # 收集口腔图片
        for img in patient.oral_images:
            if img.image_type == 'facial':
                if img.photo_type == 'frontal':
                    image_paths['facial_frontal'].append(img.image_path)
                elif img.photo_type == 'lateral':
                    image_paths['facial_lateral'].append(img.image_path)
                elif img.photo_type == 'smile':
                    image_paths['facial_smile'].append(img.image_path)
            elif img.image_type == 'intraoral' or img.image_type is None:
                image_paths['intraoral'].append(img.image_path)
        
        # 创建测试样例记录
        test_sample = TestSample(
            name=name,
            description=description,
            patient_data=json.dumps(patient_data, ensure_ascii=False),
            image_paths=json.dumps(image_paths, ensure_ascii=False),
            created_by_id=current_user.id
        )
        db.session.add(test_sample)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'测试样例"{name}"保存成功',
            'test_sample_id': test_sample.id
        })
        
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'保存失败: {str(e)}'
        }), 500


@admin_bp.route('/test_sample/list', methods=['GET'])
@login_required
def list_test_samples():
    """获取测试样例列表（管理员功能）"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': '仅管理员可访问'}), 403
    
    try:
        test_samples = TestSample.query.order_by(TestSample.created_at.desc()).all()
        samples_list = []
        for sample in test_samples:
            image_paths = json.loads(sample.image_paths) if sample.image_paths else {}
            samples_list.append({
                'id': sample.id,
                'name': sample.name,
                'description': sample.description,
                'created_at': sample.created_at.isoformat(),
                'created_by': sample.created_by.username,
                'image_counts': {
                    'medical_records': len(image_paths.get('medical_records', [])),
                    'facial_frontal': len(image_paths.get('facial_frontal', [])),
                    'facial_lateral': len(image_paths.get('facial_lateral', [])),
                    'facial_smile': len(image_paths.get('facial_smile', [])),
                    'intraoral': len(image_paths.get('intraoral', []))
                }
            })
        
        return jsonify({
            'success': True,
            'test_samples': samples_list
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'获取列表失败: {str(e)}'
        }), 500


@admin_bp.route('/test_sample/upload', methods=['POST'])
@login_required
def upload_test_sample():
    """上传测试样例（管理员功能，自动分配随机病历号）"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': '仅管理员可访问'}), 403
    
    try:
        data = request.get_json()
        test_sample_id = data.get('test_sample_id')
        
        if not test_sample_id:
            return jsonify({'success': False, 'message': '缺少test_sample_id参数'}), 400
        
        # 获取测试样例
        test_sample = TestSample.query.get(test_sample_id)
        if not test_sample:
            return jsonify({'success': False, 'message': '测试样例不存在'}), 404
        
        # 解析数据
        patient_data = json.loads(test_sample.patient_data) if test_sample.patient_data else {}
        image_paths = json.loads(test_sample.image_paths) if test_sample.image_paths else {}
        
        # 生成随机病历号
        import random
        import string
        random_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        timestamp = datetime.now().strftime('%Y%m%d')
        internal_record_id = f'TEST_{timestamp}_{random_id}'
        
        # 检查病历号是否已存在（理论上不会，但为了安全）
        from app.services.query_service import check_patient_record_id_exists
        max_attempts = 10
        attempts = 0
        while check_patient_record_id_exists(internal_record_id) and attempts < max_attempts:
            random_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            internal_record_id = f'TEST_{timestamp}_{random_id}'
            attempts += 1
        
        if attempts >= max_attempts:
            return jsonify({'success': False, 'message': '生成病历号失败，请重试'}), 500
        
        # 更新patient_data中的病历号
        patient_data['internal_record_id'] = internal_record_id
        
        # 复制图片文件
        from flask import current_app
        from werkzeug.utils import secure_filename
        import time
        
        upload_folder = current_app.config['UPLOAD_FOLDER']
        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        
        new_image_paths = {
            'medical_records': [],
            'facial_frontal': [],
            'facial_lateral': [],
            'facial_smile': [],
            'intraoral': []
        }
        
        # 复制病历图片
        medical_records_dir = os.path.join(upload_folder, 'medical_records')
        os.makedirs(medical_records_dir, exist_ok=True)
        for idx, old_path in enumerate(image_paths.get('medical_records', [])):
            old_abs_path = os.path.join(static_dir, old_path)
            if os.path.exists(old_abs_path):
                filename = secure_filename(os.path.basename(old_path))
                new_filename = f"{int(time.time())}_{idx}_{filename}"
                new_path = os.path.join('uploads', 'medical_records', new_filename)
                new_abs_path = os.path.join(medical_records_dir, new_filename)
                shutil.copy2(old_abs_path, new_abs_path)
                new_image_paths['medical_records'].append(new_path)
        
        # 复制面部图片
        facial_images_dir = os.path.join(upload_folder, 'facial_images')
        os.makedirs(facial_images_dir, exist_ok=True)
        for photo_type in ['frontal', 'lateral', 'smile']:
            key = f'facial_{photo_type}'
            for idx, old_path in enumerate(image_paths.get(key, [])):
                old_abs_path = os.path.join(static_dir, old_path)
                if os.path.exists(old_abs_path):
                    filename = secure_filename(os.path.basename(old_path))
                    new_filename = f"{int(time.time())}_{photo_type}_{idx}_{filename}"
                    new_path = os.path.join('uploads', 'facial_images', new_filename)
                    new_abs_path = os.path.join(facial_images_dir, new_filename)
                    shutil.copy2(old_abs_path, new_abs_path)
                    new_image_paths[key].append(new_path)
        
        # 复制口腔内图片
        oral_images_dir = os.path.join(upload_folder, 'oral_images')
        os.makedirs(oral_images_dir, exist_ok=True)
        for idx, old_path in enumerate(image_paths.get('intraoral', [])):
            old_abs_path = os.path.join(static_dir, old_path)
            if os.path.exists(old_abs_path):
                filename = secure_filename(os.path.basename(old_path))
                new_filename = f"{int(time.time())}_intraoral_{idx}_{filename}"
                new_path = os.path.join('uploads', 'oral_images', new_filename)
                new_abs_path = os.path.join(oral_images_dir, new_filename)
                shutil.copy2(old_abs_path, new_abs_path)
                new_image_paths['intraoral'].append(new_path)
        
        # 使用patient_service创建病人
        from app.services.patient_service import create_patient_with_files_from_paths
        patient, medical_record, error = create_patient_with_files_from_paths(
            patient_data=patient_data,
            image_paths=new_image_paths,
            uploader_id=current_user.id
        )
        
        if error:
            return jsonify({'success': False, 'message': error}), 500
        
        if not patient:
            return jsonify({'success': False, 'message': '创建病人失败'}), 500
        
        return jsonify({
            'success': True,
            'message': f'测试样例上传成功，病历号: {internal_record_id}',
            'patient_id': patient.id,
            'internal_record_id': internal_record_id
        })
        
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'上传失败: {str(e)}'
        }), 500


@admin_bp.route('/test_sample/delete', methods=['POST'])
@login_required
def delete_test_sample():
    """删除测试样例（管理员功能）"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': '仅管理员可访问'}), 403
    
    try:
        data = request.get_json()
        test_sample_id = data.get('test_sample_id')
        
        if not test_sample_id:
            return jsonify({'success': False, 'message': '缺少test_sample_id参数'}), 400
        
        # 获取测试样例
        test_sample = TestSample.query.get(test_sample_id)
        if not test_sample:
            return jsonify({'success': False, 'message': '测试样例不存在'}), 404
        
        # 删除测试样例
        db.session.delete(test_sample)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'测试样例"{test_sample.name}"已删除'
        })
        
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'删除失败: {str(e)}'
        }), 500
