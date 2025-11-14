"""审核相关业务逻辑服务"""
from datetime import datetime
from app import db
from app.models import MedicalRecord, OralImage, Patient
from app.services.patient_service import check_and_update_patient_review
from flask_login import current_user


def review_medical_record(medical_record, action, notes='', reviewer_id=None):
    """审核病历"""
    if action not in ('approve', 'reject'):
        return False, '非法操作'
    
    if reviewer_id is None:
        reviewer_id = current_user.id
    
    # 调试日志：记录审核前的状态
    print(f"[审核病历] 审核前状态: record_id={medical_record.id}, annotator_id={medical_record.annotator_id}, review_status={medical_record.review_status}")
    
    medical_record.review_status = 'approved' if action == 'approve' else 'rejected'
    medical_record.reviewer_id = reviewer_id
    medical_record.reviewed_at = datetime.utcnow()
    medical_record.review_notes = notes
    
    # 确保annotator_id不为空（如果为空，说明可能有问题）
    if not medical_record.annotator_id:
        print(f"[审核病历] 警告：病历ID={medical_record.id} 的annotator_id为空！")
    
    db.session.commit()
    
    # 调试日志：记录审核后的状态
    print(f"[审核病历] 审核后状态: record_id={medical_record.id}, annotator_id={medical_record.annotator_id}, review_status={medical_record.review_status}, reviewer_id={reviewer_id}")
    
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(medical_record.patient)
    
    return True, '审核已提交'


def review_oral_image(oral_image, action, notes='', reviewer_id=None):
    """审核单张口腔内图片"""
    if action not in ('approve', 'reject'):
        return False, '非法操作'
    
    if reviewer_id is None:
        reviewer_id = current_user.id
    
    oral_image.review_status = 'approved' if action == 'approve' else 'rejected'
    oral_image.reviewer_id = reviewer_id
    oral_image.reviewed_at = datetime.utcnow()
    oral_image.review_notes = notes
    db.session.commit()
    
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(oral_image.patient)
    
    return True, '审核已提交'


def review_oral_annotations_unified(patient, action, notes='', reviewer_id=None):
    """统一审核口腔内图片标注"""
    if action not in ('approve', 'reject'):
        return False, '非法操作'
    
    if reviewer_id is None:
        reviewer_id = current_user.id
    
    # 获取所有口腔内图片
    intraoral_images = [img for img in patient.oral_images if img.image_type == 'intraoral']
    if not intraoral_images:
        return False, '该病人没有口腔内图片'
    
    # 统一审核所有口腔内图片
    reviewed_count = 0
    for image in intraoral_images:
        if image.is_completed:  # 只审核已完成标注的图片
            image.review_status = 'approved' if action == 'approve' else 'rejected'
            image.reviewer_id = reviewer_id
            image.reviewed_at = datetime.utcnow()
            image.review_notes = notes
            reviewed_count += 1
    
    # 调试信息
    print(f"[统一审核口腔内] 患者 {patient.id}: 总图片数={len(intraoral_images)}, 已完成标注数={sum(1 for img in intraoral_images if img.is_completed)}, 实际审核数={reviewed_count}")
    
    db.session.commit()
    
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(patient)
    
    return True, f'已{"通过" if action == "approve" else "驳回"} {reviewed_count} 张口腔内图片的标注'


def review_facial_annotations_unified(patient, action, notes='', reviewer_id=None):
    """统一审核面部图片标注"""
    if action not in ('approve', 'reject'):
        return False, '非法操作'
    
    if reviewer_id is None:
        reviewer_id = current_user.id
    
    # 获取所有面部图片
    facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
    if not facial_images:
        return False, '该病人没有面部图片'
    
    # 统一审核所有面部图片
    reviewed_count = 0
    for image in facial_images:
        if image.is_completed:  # 只审核已完成标注的图片
            image.review_status = 'approved' if action == 'approve' else 'rejected'
            image.reviewer_id = reviewer_id
            image.reviewed_at = datetime.utcnow()
            image.review_notes = notes
            reviewed_count += 1
    
    # 调试信息
    print(f"[统一审核面部] 患者 {patient.id}: 总图片数={len(facial_images)}, 已完成标注数={sum(1 for img in facial_images if img.is_completed)}, 实际审核数={reviewed_count}")
    
    db.session.commit()
    
    # 如果病历与所有图片均通过，标记病人为已审核
    check_and_update_patient_review(patient)
    
    return True, f'已{"通过" if action == "approve" else "驳回"} {reviewed_count} 张面部图片的标注'

