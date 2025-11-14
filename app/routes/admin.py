"""管理员功能路由"""
from flask import Blueprint, render_template, request, jsonify, send_file
from flask_login import login_required, current_user
from sqlalchemy import or_
from app import db
from app.models import User, Patient, MedicalRecord, OralImage
import json
import csv
import zipfile
from io import BytesIO, StringIO
from datetime import datetime
from sqlalchemy import inspect

admin_bp = Blueprint('admin', __name__, url_prefix='')


@admin_bp.route('/admin')
@login_required
def admin_dashboard():
    """管理员工作台"""
    if not current_user.is_admin():
        flash('需要管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    from app.services.admin_service import get_admin_statistics, get_all_patients, get_all_users
    
    stats = get_admin_statistics()
    all_patients = get_all_patients()
    all_users = get_all_users()
    
    return render_template('admin_dashboard.html', stats=stats, all_patients=all_patients, all_users=all_users)


@admin_bp.route('/admin/user/<int:user_id>/role', methods=['POST'])
@login_required
def update_user_role(user_id):
    """更新用户角色"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    from app.services.user_service import get_user_by_id, update_user_role
    
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    data = request.get_json()
    new_role = data.get('role')
    
    success, message = update_user_role(user, new_role, current_user)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        status_code = 403 if '不能修改自己的角色' in message else 400
        return jsonify({'success': False, 'message': message}), status_code


@admin_bp.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    """删除用户"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    from app.services.user_service import get_user_by_id, delete_user
    
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    
    success, message = delete_user(user, current_user)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        status_code = 403 if '不能删除自己的账号' in message else 500
        return jsonify({'success': False, 'message': message}), status_code


@admin_bp.route('/admin/users/batch_delete', methods=['POST'])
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
    
    from app.services.user_service import batch_delete_users
    
    success, message, deleted_count, errors = batch_delete_users(user_ids, current_user)
    if success:
        return jsonify({
            'success': True,
            'message': message,
            'deleted_count': deleted_count,
            'errors': errors
        })
    else:
        status_code = 403 if '不能删除自己的账号' in message else 500
        return jsonify({'success': False, 'message': message}), status_code


@admin_bp.route('/admin/patients/batch_delete', methods=['POST'])
@login_required
def batch_delete_patients():
    """批量删除患者"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    data = request.get_json()
    patient_ids = data.get('patient_ids', [])
    
    if not patient_ids:
        return jsonify({'success': False, 'message': '请选择要删除的病人'}), 400
    
    from app.services.admin_service import batch_delete_patients
    
    success, message, deleted_count, errors = batch_delete_patients(patient_ids)
    if success:
        return jsonify({
            'success': True,
            'message': message,
            'deleted_count': deleted_count,
            'errors': errors
        })
    else:
        return jsonify({'success': False, 'message': message}), 500


@admin_bp.route('/admin/patients/batch_update_status', methods=['POST'])
@login_required
def batch_update_patient_status():
    """批量更新患者状态"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    data = request.get_json()
    patient_ids = data.get('patient_ids', [])
    new_status = data.get('status')
    
    if not patient_ids:
        return jsonify({'success': False, 'message': '请选择要更新的病人'}), 400
    
    if new_status not in ['pending', 'in_progress', 'completed', 'reviewed']:
        return jsonify({'success': False, 'message': '无效的状态'}), 400
    
    from app.services.admin_service import batch_update_patient_status
    
    success, message, updated_count, errors = batch_update_patient_status(patient_ids, new_status)
    if success:
        return jsonify({
            'success': True,
            'message': message,
            'updated_count': updated_count,
            'errors': errors
        })
    else:
        status_code = 400 if '无效的状态' in message else 500
        return jsonify({'success': False, 'message': message}), status_code


@admin_bp.route('/admin/export', methods=['GET'])
@login_required
def export_data():
    """导出数据"""
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': '需要管理员权限'}), 403
    
    format_type = request.args.get('format', 'json')
    
    # 获取所有患者数据
    patients = Patient.query.all()
    
    if format_type == 'json':
        return generate_json_report(patients)
    elif format_type == 'csv':
        return generate_csv_report(patients)
    else:
        return jsonify({'success': False, 'message': '不支持的格式'}), 400


def generate_csv_report(patients):
    """生成CSV报告"""
    output = StringIO()
    writer = csv.writer(output)
    
    # 写入表头
    writer.writerow(['病历号', '上传者', '创建时间', '状态'])
    
    # 写入数据
    for patient in patients:
        writer.writerow([
            patient.internal_record_id or f"ID_{patient.id}",
            patient.uploader.username if patient.uploader else '',
            patient.created_at.isoformat() if patient.created_at else '',
            patient.status
        ])
    
    output.seek(0)
    return send_file(
        BytesIO(output.getvalue().encode('utf-8-sig')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'patients_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )


def generate_json_report(patients):
    """生成JSON报告"""
    data = []
    for patient in patients:
        patient_data = {
            'internal_record_id': patient.internal_record_id or f"ID_{patient.id}",
            'uploader': patient.uploader.username if patient.uploader else '',
            'created_at': patient.created_at.isoformat() if patient.created_at else '',
            'medical_record': None,
            'oral_images': []
        }
        
        if patient.medical_record:
            medical = patient.medical_record
            medical_data = {}
            mapper = inspect(MedicalRecord)
            for column in mapper.columns:
                column_name = column.key
                if column_name in ['id', 'patient_id', 'annotator_id', 'reviewer_id']:
                    continue
                value = getattr(medical, column_name, None)
                if hasattr(value, 'isoformat'):
                    value = value.isoformat()
                medical_data[column_name] = value
            
            medical_data['annotator'] = medical.annotator.username if medical.annotator else None
            medical_data['reviewer'] = medical.reviewer.username if medical.reviewer else None
            patient_data['medical_record'] = medical_data
        
        for oral_image in patient.oral_images:
            oral_data = {}
            mapper = inspect(OralImage)
            for column in mapper.columns:
                column_name = column.key
                if column_name in ['id', 'patient_id', 'annotator_id', 'reviewer_id']:
                    continue
                value = getattr(oral_image, column_name, None)
                if hasattr(value, 'isoformat'):
                    value = value.isoformat()
                oral_data[column_name] = value
            
            oral_data['annotator'] = oral_image.annotator.username if oral_image.annotator else None
            oral_data['reviewer'] = oral_image.reviewer.username if oral_image.reviewer else None
            patient_data['oral_images'].append(oral_data)
        
        data.append(patient_data)
    
    return jsonify(data)

