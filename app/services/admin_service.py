"""管理员相关业务逻辑服务"""
from app import db
from app.models import User, Patient, MedicalRecord, OralImage, Annotation, FacialAnnotation
from flask import current_app
from sqlalchemy import func
from collections import defaultdict
import json
import os


def get_admin_statistics():
    """获取管理员统计信息"""
    return {
        'total_users': User.query.count(),
        'total_patients': Patient.query.count(),
        'pending_patients': Patient.query.filter_by(status='pending').count(),
        'in_progress_patients': Patient.query.filter_by(status='in_progress').count(),
        'completed_patients': Patient.query.filter_by(status='completed').count(),
        'total_medical_records': MedicalRecord.query.count(),
        'total_oral_images': OralImage.query.count(),
        'total_annotations': Annotation.query.count(),
    }


def get_all_patients():
    """获取所有患者（按时间倒序）"""
    return Patient.query.order_by(Patient.created_at.desc()).all()


def get_all_users():
    """获取所有用户（按时间倒序）"""
    return User.query.order_by(User.created_at.desc()).all()


def batch_delete_patients(patient_ids):
    """批量删除患者"""
    deleted_count = 0
    errors = []
    
    try:
        upload_folder = current_app.config['UPLOAD_FOLDER']
        
        for patient_id in patient_ids:
            patient = Patient.query.get(patient_id)
            if patient:
                # 删除关联的图片文件
                for oral_image in patient.oral_images:
                    # oral_image.image_path 格式: uploads/oral_images/filename.png 或 uploads/facial_images/filename.png
                    # 需要从 uploads/ 开始构建完整路径
                    if oral_image.image_path:
                        # 如果路径以 uploads/ 开头，直接使用；否则添加 uploads/
                        if oral_image.image_path.startswith('uploads/'):
                            image_path = os.path.join(current_app.root_path, 'static', oral_image.image_path)
                        else:
                            # 处理旧格式：可能直接是文件名或相对路径
                            path_parts = oral_image.image_path.split(os.sep)
                            if len(path_parts) >= 2:
                                subdir = path_parts[1]  # oral_images 或 facial_images
                                filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                                image_path = os.path.join(upload_folder, subdir, filename)
                            else:
                                image_path = os.path.join(upload_folder, os.path.basename(oral_image.image_path))
                        
                        if os.path.exists(image_path):
                            try:
                                os.remove(image_path)
                                print(f'[批量删除] 已删除图片文件: {image_path}')
                            except Exception as e:
                                print(f'[批量删除] 删除图片文件失败: {image_path}, {e}')
                                errors.append(f'病人 #{patient_id} 的图片文件删除失败: {image_path}')
                
                # 删除病历图片文件
                if patient.medical_record:
                    from app.models import MedicalRecordImage
                    # 删除主病历图片
                    if patient.medical_record.image_path:
                        if patient.medical_record.image_path.startswith('uploads/'):
                            main_image_path = os.path.join(current_app.root_path, 'static', patient.medical_record.image_path)
                        else:
                            path_parts = patient.medical_record.image_path.split(os.sep)
                            if len(path_parts) >= 2:
                                subdir = path_parts[1]  # medical_records
                                filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                                main_image_path = os.path.join(upload_folder, subdir, filename)
                            else:
                                main_image_path = os.path.join(upload_folder, os.path.basename(patient.medical_record.image_path))
                        
                        if os.path.exists(main_image_path):
                            try:
                                os.remove(main_image_path)
                                print(f'[批量删除] 已删除主病历图片: {main_image_path}')
                            except Exception as e:
                                print(f'[批量删除] 删除主病历图片失败: {main_image_path}, {e}')
                                errors.append(f'病人 #{patient_id} 的主病历图片删除失败')
                    
                    # 删除所有病历子图片
                    for medical_image in patient.medical_record.images:
                        if medical_image.image_path:
                            if medical_image.image_path.startswith('uploads/'):
                                image_path = os.path.join(current_app.root_path, 'static', medical_image.image_path)
                            else:
                                path_parts = medical_image.image_path.split(os.sep)
                                if len(path_parts) >= 2:
                                    subdir = path_parts[1]  # medical_records
                                    filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                                    image_path = os.path.join(upload_folder, subdir, filename)
                                else:
                                    image_path = os.path.join(upload_folder, os.path.basename(medical_image.image_path))
                            
                            if os.path.exists(image_path):
                                try:
                                    os.remove(image_path)
                                    print(f'[批量删除] 已删除病历子图片: {image_path}')
                                except Exception as e:
                                    print(f'[批量删除] 删除病历子图片失败: {image_path}, {e}')
                                    errors.append(f'病人 #{patient_id} 的病历子图片删除失败: {image_path}')
                
                # 删除面部标注记录（在删除患者之前）
                from app.models import FacialAnnotation
                facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient_id).first()
                if facial_annotation:
                    db.session.delete(facial_annotation)
                    print(f'[批量删除] 已删除面部标注记录: patient_id={patient_id}, id={facial_annotation.id}')
                
                db.session.delete(patient)
                deleted_count += 1
                print(f'[批量删除] 已删除病人记录: patient_id={patient_id}')
            else:
                errors.append(f'病人 #{patient_id} 不存在')
        
        db.session.commit()
        message = f'成功删除 {deleted_count} 个病人'
        if errors:
            message += f'，{len(errors)} 个失败'
        return True, message, deleted_count, errors
    except Exception as e:
        db.session.rollback()
        import traceback
        print(f'[批量删除] 错误: {str(e)}')
        print(f'[批量删除] 错误堆栈:\n{traceback.format_exc()}')
        return False, f'批量删除失败: {str(e)}', deleted_count, errors


def batch_update_patient_status(patient_ids, new_status):
    """批量更新患者状态"""
    if new_status not in ['pending', 'in_progress', 'completed', 'reviewed']:
        return False, '无效的状态', 0, []
    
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
        message = f'成功更新 {updated_count} 个病人的状态'
        if errors:
            message += f'，{len(errors)} 个失败'
        return True, message, updated_count, errors
    except Exception as e:
        db.session.rollback()
        return False, f'批量更新失败: {str(e)}', updated_count, errors


def get_user_statistics(user_id):
    """获取用户详细统计数据"""
    user = User.query.get_or_404(user_id)
    
    stats = {
        'user': user,
        'upload': {
            'patients_count': 0,
            'medical_records_count': 0,
            'images_count': 0,
            'facial_images_count': 0,
            'intraoral_images_count': 0
        },
        'annotation': {
            'medical_records_count': 0,
            'images_count': 0,
            'facial_images_count': 0,
            'intraoral_images_count': 0,
            'annotation_types': defaultdict(int),  # 标注类型统计
            'total_annotations': 0
        },
        'review': {
            'medical_records_count': 0,
            'images_count': 0,
            'facial_images_count': 0,
            'intraoral_images_count': 0,
            'approved_count': 0,
            'rejected_count': 0
        }
    }
    
    # 上传统计
    uploaded_patients = Patient.query.filter_by(uploader_id=user_id).all()
    stats['upload']['patients_count'] = len(uploaded_patients)
    
    for patient in uploaded_patients:
        if patient.medical_record:
            stats['upload']['medical_records_count'] += 1
        
        for img in patient.oral_images:
            stats['upload']['images_count'] += 1
            if img.image_type == 'facial':
                stats['upload']['facial_images_count'] += 1
            else:
                stats['upload']['intraoral_images_count'] += 1
    
    # 标注统计
    annotated_medical_records = MedicalRecord.query.filter_by(annotator_id=user_id).all()
    stats['annotation']['medical_records_count'] = len(annotated_medical_records)
    
    annotated_images = OralImage.query.filter_by(annotator_id=user_id).all()
    stats['annotation']['images_count'] = len(annotated_images)
    
    for img in annotated_images:
        if img.image_type == 'facial':
            stats['annotation']['facial_images_count'] += 1
        else:
            stats['annotation']['intraoral_images_count'] += 1
            
            # 统计该图片的标注类型
            annotations = Annotation.query.filter_by(oral_image_id=img.id).all()
            for ann in annotations:
                stats['annotation']['annotation_types'][ann.annotation_type] += 1
                stats['annotation']['total_annotations'] += 1
    
    # 审核统计
    reviewed_medical_records = MedicalRecord.query.filter_by(reviewer_id=user_id).all()
    stats['review']['medical_records_count'] = len(reviewed_medical_records)
    
    for record in reviewed_medical_records:
        if record.review_status == 'approved':
            stats['review']['approved_count'] += 1
        elif record.review_status == 'rejected':
            stats['review']['rejected_count'] += 1
    
    reviewed_images = OralImage.query.filter_by(reviewer_id=user_id).all()
    stats['review']['images_count'] = len(reviewed_images)
    
    for img in reviewed_images:
        if img.image_type == 'facial':
            stats['review']['facial_images_count'] += 1
        else:
            stats['review']['intraoral_images_count'] += 1
        
        if img.review_status == 'approved':
            stats['review']['approved_count'] += 1
        elif img.review_status == 'rejected':
            stats['review']['rejected_count'] += 1
    
    # 将defaultdict转换为普通dict
    stats['annotation']['annotation_types'] = dict(stats['annotation']['annotation_types'])
    
    return stats

