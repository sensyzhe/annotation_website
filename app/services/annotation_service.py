"""标注相关业务逻辑服务"""
import json
from app import db
from app.models import Annotation, OralImage, MedicalRecord, FacialAnnotation
from app.services.patient_service import check_and_update_patient_status
from flask_login import current_user


def save_oral_annotations(oral_image, annotations_data, annotator_id):
    """保存口腔图片标注数据"""
    # 检查权限
    if oral_image.annotator_id and oral_image.annotator_id != annotator_id:
        return False, '只有标注者可以保存'
    
    # 首次保存时分配标注者
    if not oral_image.annotator_id:
        oral_image.annotator_id = annotator_id
        oral_image.patient.status = 'in_progress'
    
    # 删除旧的标注
    Annotation.query.filter_by(oral_image_id=oral_image.id).delete()
    
    # 保存新的标注
    for ann_data in annotations_data:
        # 将drawMode保存到attributes中（如果存在）
        attributes = ann_data.get('attributes', {})
        if isinstance(attributes, str):
            attributes = json.loads(attributes) if attributes else {}
        if 'drawMode' in ann_data:
            attributes['drawMode'] = ann_data['drawMode']
        
        annotation = Annotation(
            oral_image_id=oral_image.id,
            annotation_type=ann_data.get('annotation_type', 'tooth_position'),
            tooth_position=ann_data.get('tooth_position'),
            points=json.dumps(ann_data.get('points', [])) if ann_data.get('points') else None,
            color=ann_data.get('color'),
            attributes=json.dumps(attributes, ensure_ascii=False) if attributes else None,
            notes=ann_data.get('notes', '')
        )
        db.session.add(annotation)
    
    db.session.commit()
    return True, '保存成功'


def complete_oral_image(oral_image, annotator_id, annotations_data=None):
    """完成口腔图片标注（统一标注：完成一张时，该患者的所有口腔内图片都视为完成）"""
    # 检查权限
    if oral_image.annotator_id and oral_image.annotator_id != annotator_id:
        return False, '只有标注者可以完成标注'
    
    patient = oral_image.patient
    
    # 先保存当前图片的标注数据（如果提供）
    if annotations_data:
        Annotation.query.filter_by(oral_image_id=oral_image.id).delete()
        for ann_data in annotations_data:
            annotation = Annotation(
                oral_image_id=oral_image.id,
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
            img.annotator_id = annotator_id
        
        # 标记为完成并重置审核状态（允许被驳回的标注重新提交）
        if not img.is_completed:
            img.is_completed = True
            img.review_status = 'pending'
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
    
    return True, f'已完成 {len(intraoral_images)} 张口腔内图片的标注并已重新提交审核'


def complete_medical_record(medical_record, annotator_id):
    """完成病历标注"""
    # 检查权限
    if medical_record.annotator_id and medical_record.annotator_id != annotator_id:
        return False, '只有标注者可以完成标注'
    
    # 如果还没有标注者，设置为当前用户
    if not medical_record.annotator_id:
        medical_record.annotator_id = annotator_id
        medical_record.patient.status = 'in_progress'
    
    # 标记病历标注完成并重置审核状态
    medical_record.is_completed = True
    medical_record.review_status = 'pending'
    medical_record.reviewer_id = None
    medical_record.reviewed_at = None
    medical_record.review_notes = None
    db.session.commit()
    
    # 检查是否所有标注都完成
    check_and_update_patient_status(medical_record.patient)
    
    return True, '病历标注已完成并已重新提交审核'


def save_facial_annotations(patient, annotations_by_image=None, notes='', annotator_id=None):
    """保存统一面部图片标注数据（按图片ID组织，每张图片独立）
    
    Args:
        annotations_by_image: 按图片ID组织的标注数据，格式为 {imageId: {landmark_points: [], annotation_data: {}, photo_type: ''}}
        notes: 备注信息
        annotator_id: 标注者ID（如果为None，则使用current_user.id）
    """
    from flask_login import current_user
    
    if annotator_id is None:
        annotator_id = current_user.id
    
    facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient.id).first()
    
    if not facial_annotation:
        facial_annotation = FacialAnnotation(patient_id=patient.id)
        db.session.add(facial_annotation)
        # 首次保存时更新患者状态
        patient.status = 'in_progress'
    
    # 检查权限：如果已有标注者且不是当前用户，则不允许保存
    if facial_annotation.annotator_id and facial_annotation.annotator_id != annotator_id:
        return False, '只有标注者可以保存'
    
    # 首次保存时分配标注者
    if not facial_annotation.annotator_id:
        facial_annotation.annotator_id = annotator_id
        patient.status = 'in_progress'
    
    # 保存标注数据（按图片ID存储）
    # 注意：annotations_by_image可能是空字典{}，但仍然需要保存（表示清空所有标注）
    if annotations_by_image is not None:
        print(f"[保存面部标注] patient_id={patient.id}")
        print(f"[保存面部标注] annotations_by_image keys: {list(annotations_by_image.keys()) if isinstance(annotations_by_image, dict) else 'not dict'}")
        print(f"[保存面部标注] annotations_by_image内容预览: {str(annotations_by_image)[:200]}")
        facial_annotation.annotations_by_type = json.dumps(annotations_by_image, ensure_ascii=False)
        print(f"[保存面部标注] 保存成功，JSON长度: {len(facial_annotation.annotations_by_type)}")
    else:
        print(f"[保存面部标注] 警告：annotations_by_image为空")
        # 即使为空，也保存一个空字典，表示已清空所有标注
        facial_annotation.annotations_by_type = json.dumps({}, ensure_ascii=False)
        print(f"[保存面部标注] 保存空字典（清空所有标注）")
    
    facial_annotation.notes = notes
    # 保存时设置为未完成（除非明确提交）
    facial_annotation.is_completed = False
    
    db.session.commit()
    print(f"[保存面部标注] 数据库提交成功")
    return True, '面部标注保存成功'


def get_facial_annotations(patient):
    """获取统一面部图片标注数据（按图片ID组织）
    
    返回格式：
    {
        'annotations_by_image': {imageId: {landmark_points: [], annotation_data: {}, photo_type: ''}},
        'notes': ''
    }
    """
    facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient.id).first()
    
    print(f"[获取面部标注] patient_id={patient.id}, facial_annotation存在: {facial_annotation is not None}")
    
    if facial_annotation and facial_annotation.annotations_by_type:
        try:
            data = json.loads(facial_annotation.annotations_by_type)
            print(f"[获取面部标注] 解析成功，数据类型: {type(data)}")
            print(f"[获取面部标注] 数据keys: {list(data.keys()) if isinstance(data, dict) else 'not dict'}")
            
            if isinstance(data, dict):
                return {
                    'annotations_by_image': data,
                    'notes': facial_annotation.notes or ''
                }
            else:
                print(f"[获取面部标注] 数据不是dict类型")
        except (json.JSONDecodeError, TypeError) as e:
            print(f"[获取面部标注] 解析JSON失败: {e}")
            import traceback
            print(f"[获取面部标注] 错误堆栈: {traceback.format_exc()}")
    
    print(f"[获取面部标注] 未找到标注数据或数据为空，返回默认空数据")
    return {
        'annotations_by_image': {},
        'notes': facial_annotation.notes if facial_annotation else ''
    }


def complete_facial_annotations(patient, annotator_id):
    """完成面部图片标注（统一标注：完成时，该患者的所有面部图片都视为完成）"""
    # 检查权限：检查FacialAnnotation的标注者
    facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient.id).first()
    if facial_annotation and facial_annotation.annotator_id and facial_annotation.annotator_id != annotator_id:
        return False, '只有标注者可以完成标注'
    
    # 获取该患者的所有面部图片（统一标注）
    facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
    
    # 统一完成所有面部图片的标注
    completed_count = 0
    for img in facial_images:
        # 如果还没有标注者，设置为当前用户
        if not img.annotator_id:
            img.annotator_id = annotator_id
        
        # 标记为完成并重置审核状态（允许被驳回的标注重新提交）
        if not img.is_completed:
            img.is_completed = True
            img.review_status = 'pending'
            img.reviewer_id = None
            img.reviewed_at = None
            img.review_notes = None
            completed_count += 1
        else:
            # 即使已完成，也重置审核状态（允许被驳回的标注重新提交）
            img.review_status = 'pending'
            img.reviewer_id = None
            img.reviewed_at = None
            img.review_notes = None
    
    # 更新FacialAnnotation的完成状态
    if facial_annotation:
        if not facial_annotation.annotator_id:
            facial_annotation.annotator_id = annotator_id
        facial_annotation.is_completed = True
    else:
        # 如果不存在FacialAnnotation，创建一个（虽然不应该发生）
        facial_annotation = FacialAnnotation(patient_id=patient.id, annotator_id=annotator_id, is_completed=True)
        db.session.add(facial_annotation)
    
    # 更新患者状态
    if patient.status != 'in_progress' and patient.status != 'completed':
        patient.status = 'in_progress'
    
    db.session.commit()
    
    # 检查是否所有标注都完成
    check_and_update_patient_status(patient)
    
    return True, f'已完成 {len(facial_images)} 张面部图片的标注并已重新提交审核'

