"""数据查询服务 - 封装所有数据库查询逻辑"""
from app import db
from app.models import Patient, MedicalRecord, OralImage, Annotation, User
from sqlalchemy import or_
from collections import defaultdict


def get_patients_by_uploader(uploader_id):
    """获取指定上传者的所有患者"""
    return Patient.query.filter_by(uploader_id=uploader_id).order_by(Patient.created_at.desc()).all()


def get_pending_medical_records():
    """获取所有待标注的病历（包括识别成功和识别失败的情况）
    
    修改逻辑：只要没有标注者，就应该显示在待标注列表中。
    不再要求必须等待大模型处理完成，因为：
    1. 没有文字的病历不会调用大模型，应该立即显示
    2. 大模型处理可能需要较长时间，用户可以先查看OCR结果
    3. 即使大模型处理失败，也需要人工标注
    """
    from sqlalchemy import or_, and_
    import json
    
    # 查询所有没有标注者的病历
    all_records = MedicalRecord.query.filter(
        MedicalRecord.annotator_id.is_(None)
    ).order_by(MedicalRecord.created_at.desc()).all()
    
    # 过滤出应该显示的病历
    pending_records = []
    for record in all_records:
        # 检查OCR结果是否为空（没有文字）
        has_text = False
        if record.ocr_results:
            try:
                ocr_results = json.loads(record.ocr_results)
                if isinstance(ocr_results, list):
                    # 检查是否有任何OCR结果包含文字
                    has_text = any(
                        isinstance(r, dict) and r.get('full_text', '').strip()
                        for r in ocr_results
                    )
                elif isinstance(ocr_results, str):
                    has_text = bool(ocr_results.strip())
            except:
                # 如果解析失败，假设有内容
                has_text = bool(record.ocr_results.strip() if record.ocr_results else False)
        
        # 如果OCR结果为空（没有文字），无论大模型状态如何，都应该显示
        if not has_text:
            pending_records.append(record)
            continue
        
        # 如果OCR结果有文字，检查大模型处理状态
        llm_status = record.llm_processing_status
        
        # 以下情况都应该显示：
        # 1. 大模型处理完成
        # 2. 大模型处理失败
        # 3. 大模型正在处理中（用户可以先查看OCR结果）
        # 4. 大模型未开始或状态为None（可能是刚完成OCR，还没开始处理）
        if (llm_status == 'completed' or 
            llm_status == 'failed' or 
            llm_status == 'processing' or 
            llm_status is None or 
            llm_status == 'not_started'):
            pending_records.append(record)
            continue
    
    return pending_records


def get_pending_oral_images():
    """获取所有待标注的口腔图片（未分配标注者且未完成标注）
    所有图片都显示，包括正在AI识别中的面部图片
    在查询时自动处理pending状态的面部图片（最可靠的方法）
    """
    from sqlalchemy import or_
    from app import db
    
    # 先查询pending状态的面部图片并自动处理
    try:
        from app.services.facial_ai_service import auto_process_facial_image
        
        pending_facial = OralImage.query.filter(
            OralImage.image_type == 'facial',
            OralImage.ai_processing_status == 'pending',
            OralImage.annotator_id.is_(None),
            OralImage.is_completed.is_(False)
        ).order_by(OralImage.created_at.asc()).limit(10).all()  # 每次最多处理10张，避免阻塞
        
        if pending_facial:
            print(f'[待标注查询] 发现 {len(pending_facial)} 张pending面部图片，开始自动处理...')
            for img in pending_facial:
                try:
                    # 确保在数据库会话中处理
                    db.session.refresh(img)
                    result = auto_process_facial_image(img.id)
                    if result:
                        print(f'[待标注查询] ✅ 图片 {img.id} 处理成功')
                    else:
                        print(f'[待标注查询] ❌ 图片 {img.id} 处理失败')
                except Exception as e:
                    print(f'[待标注查询] ⚠️ 图片 {img.id} 处理异常: {e}')
                    import traceback
                    traceback.print_exc()
                    # 确保数据库会话正常
                    try:
                        db.session.rollback()
                    except:
                        pass
    except Exception as e:
        print(f'[待标注查询] ⚠️ 自动处理pending图片时出错: {e}')
        import traceback
        traceback.print_exc()
        # 确保数据库会话正常
        try:
            db.session.rollback()
        except:
            pass
    
    # 查询所有待标注图片
    try:
        result = OralImage.query.filter(
            OralImage.annotator_id.is_(None),
            OralImage.is_completed.is_(False)  # 排除已完成的图片
        ).order_by(OralImage.created_at.desc()).all()
        
        # 调试信息
        facial_count = len([img for img in result if img.image_type == 'facial'])
        intraoral_count = len([img for img in result if img.image_type == 'intraoral'])
        processing_count = len([img for img in result if img.image_type == 'facial' and img.ai_processing_status == 'processing'])
        pending_count = len([img for img in result if img.image_type == 'facial' and img.ai_processing_status == 'pending'])
        completed_count = len([img for img in result if img.image_type == 'facial' and img.ai_processing_status == 'completed'])
        
        print(f'[待标注查询] 返回 {len(result)} 张图片（面部: {facial_count}, 口腔内: {intraoral_count}）')
        print(f'  [面部图片状态] processing: {processing_count}, pending: {pending_count}, completed: {completed_count}')
        
        return result
    except Exception as e:
        print(f'[待标注查询] ❌ 查询待标注图片时出错: {e}')
        import traceback
        traceback.print_exc()
        # 返回空列表而不是抛出异常
        return []


def group_pending_images_by_patient(pending_images):
    """按患者分组待标注图片"""
    groups = {}
    for img in pending_images:
        if not img.patient:
            continue
        patient_id = img.patient_id
        if patient_id not in groups:
            groups[patient_id] = {
                'patient': img.patient,
                'facial_images': [],
                'intraoral_images': []
            }
        
        image_type = img.image_type or 'intraoral'
        if image_type == 'facial':
            groups[patient_id]['facial_images'].append(img)
        else:
            groups[patient_id]['intraoral_images'].append(img)
    
    return [
        {
            'patient': group['patient'],
            'facial_images': group['facial_images'],
            'intraoral_images': group['intraoral_images'],
            'has_facial': len(group['facial_images']) > 0,
            'has_intraoral': len(group['intraoral_images']) > 0
        }
        for group in groups.values()
        if group['patient'] and (len(group['facial_images']) > 0 or len(group['intraoral_images']) > 0)
    ]


def get_in_progress_annotations(annotator_id):
    """获取指定标注者正在标注但未完成的内容（标注中）
    
    Args:
        annotator_id: 标注者ID
    
    Returns:
        包含病历、面部图片、口腔内图片的字典，格式与get_annotations_by_annotator相同
    """
    from collections import defaultdict
    from app.models import FacialAnnotation
    
    # 获取正在标注的病历（有标注者但未完成）
    medical_records = MedicalRecord.query.filter(
        MedicalRecord.annotator_id == annotator_id,
        MedicalRecord.is_completed.is_(False)  # 未完成
    ).order_by(MedicalRecord.updated_at.desc()).all()
    
    # 获取正在标注的图片（有标注者但未完成）
    all_oral_images = OralImage.query.filter(
        OralImage.annotator_id == annotator_id,
        OralImage.is_completed.is_(False)  # 未完成
    ).order_by(OralImage.updated_at.desc()).all()
    
    # 分离面部图片和口腔内图片
    facial_images = [img for img in all_oral_images if (img.image_type or 'intraoral') == 'facial']
    intraoral_images = [img for img in all_oral_images if (img.image_type or 'intraoral') == 'intraoral']
    
    # 获取正在标注的面部标注（FacialAnnotation表）
    facial_annotations = FacialAnnotation.query.filter(
        FacialAnnotation.annotator_id == annotator_id,
        FacialAnnotation.is_completed.is_(False)  # 未完成
    ).order_by(FacialAnnotation.updated_at.desc()).all()
    
    # 按患者分组面部图片（从OralImage表）
    facial_by_patient = defaultdict(list)
    for img in facial_images:
        if img.patient:
            facial_by_patient[img.patient_id].append(img)
    
    # 添加FacialAnnotation中的面部标注
    for fa in facial_annotations:
        if fa.patient:
            patient_id = fa.patient_id
            # 获取该患者的所有面部图片
            patient_facial_images = [img for img in fa.patient.oral_images if img.image_type == 'facial']
            if patient_facial_images:
                # 如果该患者不在facial_by_patient中，或者需要更新
                if patient_id not in facial_by_patient:
                    facial_by_patient[patient_id] = patient_facial_images
                else:
                    # 合并图片列表（去重）
                    existing_ids = {img.id for img in facial_by_patient[patient_id]}
                    for img in patient_facial_images:
                        if img.id not in existing_ids:
                            facial_by_patient[patient_id].append(img)
    
    facial_patients = []
    for patient_id, images in facial_by_patient.items():
        if images:
            latest_image = max(images, key=lambda x: x.updated_at)
            # 查找对应的FacialAnnotation更新时间
            fa = next((fa for fa in facial_annotations if fa.patient_id == patient_id), None)
            updated_at = fa.updated_at if fa else latest_image.updated_at
            facial_patients.append({
                'patient': images[0].patient,
                'images': images,
                'image_count': len(images),
                'updated_at': updated_at,
                'latest_image': latest_image
            })
    
    facial_patients.sort(key=lambda x: x['updated_at'], reverse=True)
    
    # 按患者分组口腔内图片
    intraoral_by_patient = defaultdict(list)
    for img in intraoral_images:
        if img.patient:
            intraoral_by_patient[img.patient_id].append(img)
    
    intraoral_patients = []
    for patient_id, images in intraoral_by_patient.items():
        if images:
            latest_image = max(images, key=lambda x: x.updated_at)
            intraoral_patients.append({
                'patient': images[0].patient,
                'images': images,
                'image_count': len(images),
                'updated_at': latest_image.updated_at,
                'latest_image': latest_image
            })
    
    intraoral_patients.sort(key=lambda x: x['updated_at'], reverse=True)
    
    # 统计总数
    total_count = len(medical_records) + len(facial_patients) + len(intraoral_patients)
    
    return {
        'medical_records': medical_records,
        'oral_images': all_oral_images,
        'facial_images': facial_images,
        'intraoral_images': intraoral_images,
        'facial_patients': facial_patients,
        'intraoral_patients': intraoral_patients,
        'total_count': total_count
    }


def get_annotations_by_annotator(annotator_id, include_all_for_admin=False):
    """获取指定标注者的所有标注
    
    Args:
        annotator_id: 标注者ID
        include_all_for_admin: 如果是True且用户是admin，则返回所有标注（用于管理员查看）
    """
    from collections import defaultdict
    
    # 如果 include_all_for_admin 为 True，管理员可以看到所有标注
    if include_all_for_admin:
        from app.models import User
        user = User.query.get(annotator_id)
        if user and user.is_admin():
            # 管理员查看所有标注
            medical_records = MedicalRecord.query.filter(
                MedicalRecord.annotator_id.isnot(None)
            ).order_by(MedicalRecord.updated_at.desc()).all()
            all_oral_images = OralImage.query.filter(
                OralImage.annotator_id.isnot(None)
            ).order_by(OralImage.updated_at.desc()).all()
        else:
            # 非管理员，只查看自己的
            medical_records = MedicalRecord.query.filter_by(
                annotator_id=annotator_id
            ).order_by(MedicalRecord.updated_at.desc()).all()
            all_oral_images = OralImage.query.filter_by(
                annotator_id=annotator_id
            ).order_by(OralImage.updated_at.desc()).all()
    else:
        medical_records = MedicalRecord.query.filter_by(
            annotator_id=annotator_id
        ).order_by(MedicalRecord.updated_at.desc()).all()
        
        # 获取所有标注的图片（包括面部和口腔内）
        all_oral_images = OralImage.query.filter_by(
            annotator_id=annotator_id
        ).order_by(OralImage.updated_at.desc()).all()
    
    # 分离面部图片和口腔内图片
    # 注意：image_type 可能为 None，默认为 'intraoral'
    facial_images = [img for img in all_oral_images if (img.image_type or 'intraoral') == 'facial']
    intraoral_images = [img for img in all_oral_images if (img.image_type or 'intraoral') == 'intraoral']
    
    # 按患者分组面部图片（因为面部标注是统一标注的）
    facial_by_patient = defaultdict(list)
    for img in facial_images:
        if img.patient:
            facial_by_patient[img.patient_id].append(img)
    
    # 转换为列表，每个患者一个条目
    facial_patients = []
    for patient_id, images in facial_by_patient.items():
        if images:  # 确保有图片
            # 使用第一个图片的更新时间作为该患者面部标注的更新时间
            latest_image = max(images, key=lambda x: x.updated_at)
            facial_patients.append({
                'patient': images[0].patient,
                'images': images,
                'image_count': len(images),
                'updated_at': latest_image.updated_at,
                'latest_image': latest_image
            })
    
    # 按更新时间排序
    facial_patients.sort(key=lambda x: x['updated_at'], reverse=True)
    
    # 按患者分组口腔内图片（因为同一患者的口腔内图片是统一标注的）
    intraoral_by_patient = defaultdict(list)
    for img in intraoral_images:
        if img.patient:
            intraoral_by_patient[img.patient_id].append(img)
    
    # 转换为列表，每个患者一个条目
    intraoral_patients = []
    for patient_id, images in intraoral_by_patient.items():
        if images:  # 确保有图片
            # 使用第一个图片的更新时间作为该患者口腔内标注的更新时间
            latest_image = max(images, key=lambda x: x.updated_at)
            intraoral_patients.append({
                'patient': images[0].patient,
                'images': images,
                'image_count': len(images),
                'updated_at': latest_image.updated_at,
                'latest_image': latest_image
            })
    
    # 按更新时间排序
    intraoral_patients.sort(key=lambda x: x['updated_at'], reverse=True)
    
    # 统计：按组数统计（病历数 + 面部患者组数 + 口腔内患者组数）
    total_count = len(medical_records) + len(facial_patients) + len(intraoral_patients)
    
    return {
        'medical_records': medical_records,
        'oral_images': all_oral_images,  # 保留向后兼容
        'facial_images': facial_images,
        'intraoral_images': intraoral_images,  # 保留向后兼容
        'facial_patients': facial_patients,  # 按患者分组的面部标注
        'intraoral_patients': intraoral_patients,  # 按患者分组的口腔内标注
        'total_count': total_count  # 按组数统计
    }


def get_rejected_annotations_by_annotator(annotator_id):
    """获取指定标注者被驳回的标注（按患者分组）"""
    from sqlalchemy import and_
    from collections import defaultdict
    
    # 查询被驳回的病历（必须是由该标注者标注的）
    medical_records = MedicalRecord.query.filter(
        and_(
            MedicalRecord.annotator_id == annotator_id,
            MedicalRecord.review_status == 'rejected'
        )
    ).order_by(MedicalRecord.reviewed_at.desc()).all()
    
    # 查询被驳回的口腔图片（必须是由该标注者标注的）
    oral_images = OralImage.query.filter(
        and_(
            OralImage.annotator_id == annotator_id,
            OralImage.review_status == 'rejected'
        )
    ).order_by(OralImage.reviewed_at.desc()).all()
    
    # 分离面部图片和口腔内图片
    facial_images = [img for img in oral_images if (img.image_type or 'intraoral') == 'facial']
    intraoral_images = [img for img in oral_images if (img.image_type or 'intraoral') != 'facial']
    
    # 按患者分组面部图片
    facial_by_patient = defaultdict(list)
    for img in facial_images:
        facial_by_patient[img.patient_id].append(img)
    
    facial_patients = []
    for patient_id, images in facial_by_patient.items():
        patient = images[0].patient
        # 获取最新的审核时间
        latest_reviewed_at = max(img.reviewed_at for img in images if img.reviewed_at)
        facial_patients.append({
            'patient': patient,
            'images': images,
            'image_count': len(images),
            'reviewed_at': latest_reviewed_at,
            'reviewer': images[0].reviewer if images[0].reviewer else None,
            'review_notes': images[0].review_notes if images[0].review_notes else None
        })
    facial_patients.sort(key=lambda x: x['reviewed_at'], reverse=True)
    
    # 按患者分组口腔内图片
    intraoral_by_patient = defaultdict(list)
    for img in intraoral_images:
        intraoral_by_patient[img.patient_id].append(img)
    
    intraoral_patients = []
    for patient_id, images in intraoral_by_patient.items():
        patient = images[0].patient
        # 获取最新的审核时间
        latest_reviewed_at = max(img.reviewed_at for img in images if img.reviewed_at)
        intraoral_patients.append({
            'patient': patient,
            'images': images,
            'image_count': len(images),
            'reviewed_at': latest_reviewed_at,
            'reviewer': images[0].reviewer if images[0].reviewer else None,
            'review_notes': images[0].review_notes if images[0].review_notes else None
        })
    intraoral_patients.sort(key=lambda x: x['reviewed_at'], reverse=True)
    
    # 调试日志
    print(f"[获取被驳回标注] annotator_id={annotator_id}")
    print(f"[获取被驳回标注] 找到 {len(medical_records)} 条被驳回的病历")
    print(f"[获取被驳回标注] 找到 {len(facial_images)} 张被驳回的面部图片，{len(intraoral_images)} 张被驳回的口腔内图片")
    print(f"[获取被驳回标注] 面部患者分组: {len(facial_patients)} 个，口腔内患者分组: {len(intraoral_patients)} 个")
    
    # 按组数统计
    total_count = len(medical_records) + len(facial_patients) + len(intraoral_patients)
    
    return {
        'medical_records': medical_records,
        'oral_images': oral_images,  # 保留向后兼容
        'facial_patients': facial_patients,  # 按患者分组的面部标注
        'intraoral_patients': intraoral_patients,  # 按患者分组的口腔内标注
        'total_count': total_count
    }


def get_approved_annotations_by_annotator(annotator_id):
    """获取指定标注者已通过的标注（按患者分组）"""
    from collections import defaultdict
    
    medical_records = MedicalRecord.query.filter_by(
        annotator_id=annotator_id,
        review_status='approved'
    ).order_by(MedicalRecord.reviewed_at.desc()).all()
    
    oral_images = OralImage.query.filter_by(
        annotator_id=annotator_id,
        review_status='approved'
    ).order_by(OralImage.reviewed_at.desc()).all()
    
    # 分离面部图片和口腔内图片
    facial_images = [img for img in oral_images if (img.image_type or 'intraoral') == 'facial']
    intraoral_images = [img for img in oral_images if (img.image_type or 'intraoral') != 'facial']
    
    # 按患者分组面部图片
    facial_by_patient = defaultdict(list)
    for img in facial_images:
        facial_by_patient[img.patient_id].append(img)
    
    facial_patients = []
    for patient_id, images in facial_by_patient.items():
        patient = images[0].patient
        # 获取最新的审核时间
        latest_reviewed_at = max(img.reviewed_at for img in images if img.reviewed_at)
        facial_patients.append({
            'patient': patient,
            'images': images,
            'image_count': len(images),
            'reviewed_at': latest_reviewed_at,
            'reviewer': images[0].reviewer if images[0].reviewer else None
        })
    facial_patients.sort(key=lambda x: x['reviewed_at'], reverse=True)
    
    # 按患者分组口腔内图片
    intraoral_by_patient = defaultdict(list)
    for img in intraoral_images:
        intraoral_by_patient[img.patient_id].append(img)
    
    intraoral_patients = []
    for patient_id, images in intraoral_by_patient.items():
        patient = images[0].patient
        # 获取最新的审核时间
        latest_reviewed_at = max(img.reviewed_at for img in images if img.reviewed_at)
        intraoral_patients.append({
            'patient': patient,
            'images': images,
            'image_count': len(images),
            'reviewed_at': latest_reviewed_at,
            'reviewer': images[0].reviewer if images[0].reviewer else None
        })
    intraoral_patients.sort(key=lambda x: x['reviewed_at'], reverse=True)
    
    return {
        'medical_records': medical_records,
        'oral_images': oral_images,  # 保留向后兼容
        'facial_patients': facial_patients,  # 按患者分组的面部标注
        'intraoral_patients': intraoral_patients  # 按患者分组的口腔内标注
    }


def get_pending_review_items():
    """获取所有待审核的项目"""
    pending_records = (MedicalRecord.query
                       .filter(MedicalRecord.is_completed.is_(True))
                       .filter(or_(MedicalRecord.review_status.is_(None), MedicalRecord.review_status == 'pending'))
                       .all())
    
    pending_images = (OralImage.query
                      .filter(OralImage.is_completed.is_(True))
                      .filter(or_(OralImage.review_status.is_(None), OralImage.review_status == 'pending'))
                      .all())
    
    # 按患者分组
    pending_intraoral_by_patient = defaultdict(list)
    pending_facial_by_patient = defaultdict(list)
    
    for img in pending_images:
        if img.image_type == 'intraoral':
            pending_intraoral_by_patient[img.patient_id].append(img)
        elif img.image_type == 'facial':
            pending_facial_by_patient[img.patient_id].append(img)
    
    return {
        'records': pending_records,
        'images': pending_images,
        'intraoral_by_patient': dict(pending_intraoral_by_patient),
        'facial_by_patient': dict(pending_facial_by_patient)
    }


def get_reviewed_items(limit=200):
    """获取已审核的项目（按患者分组）"""
    from sqlalchemy import or_
    
    # 查询所有已审核的病历（包括通过和驳回）
    reviewed_records = (MedicalRecord.query
                        .filter(or_(MedicalRecord.review_status == 'approved', 
                                   MedicalRecord.review_status == 'rejected'))
                        .filter(MedicalRecord.reviewed_at.isnot(None))  # 确保有审核时间
                        .order_by(MedicalRecord.reviewed_at.desc())
                        .limit(limit)
                        .all())
    
    # 查询所有已审核的图片（包括通过和驳回）
    # 不要求 reviewed_at，因为统一审核时可能没有设置时间
    reviewed_images = (OralImage.query
                      .filter(or_(OralImage.review_status == 'approved', 
                                 OralImage.review_status == 'rejected'))
                      .order_by(OralImage.id.desc())  # 按ID降序
                      .limit(limit)
                      .all())
    
    # 调试信息
    print(f"[已审核查询] 查询到 {len(reviewed_images)} 张已审核的图片")
    if reviewed_images:
        # 打印前5张图片的状态信息
        for img in reviewed_images[:5]:
            print(f"  图片 {img.id}: patient_id={img.patient_id}, image_type={repr(img.image_type)}, review_status={img.review_status}, is_completed={img.is_completed}, reviewed_at={img.reviewed_at}")
    else:
        print(f"[已审核查询-警告] 没有找到任何已审核的图片")
    
    # 分离口腔内图片和面部图片（不分组，直接返回列表）
    reviewed_intraoral = []
    reviewed_facial = []
    
    print(f"[已审核分离] 开始分离 {len(reviewed_images)} 张图片")
    for img in reviewed_images:
        # 使用和待审核完全一样的判断逻辑
        # 注意：image_type 可能是 None，需要处理
        image_type = img.image_type
        if image_type is None:
            image_type = 'intraoral'  # 默认为口腔内图片
        
        print(f"[已审核分离] 图片 {img.id}: image_type={repr(img.image_type)}, 处理后={image_type}, type={type(image_type)}")
        
        # 确保字符串比较
        image_type_str = str(image_type).strip().lower() if image_type else 'intraoral'
        
        if image_type_str == 'intraoral':
            reviewed_intraoral.append(img)
            print(f"  -> 添加到口腔内列表 (当前列表长度: {len(reviewed_intraoral)})")
        elif image_type_str == 'facial':
            reviewed_facial.append(img)
            print(f"  -> 添加到面部列表 (当前列表长度: {len(reviewed_facial)})")
        else:
            # 默认为口腔内图片（兼容旧数据或None值）
            reviewed_intraoral.append(img)
            print(f"  -> 未知类型 '{image_type_str}'，默认为口腔内 (当前列表长度: {len(reviewed_intraoral)})")
    
    print(f"[已审核查询] 分离完成 - 口腔内图片: {len(reviewed_intraoral)} 张, 面部图片: {len(reviewed_facial)} 张")
    
    # 验证返回的列表
    print(f"[已审核查询] 返回前验证 - intraoral列表长度: {len(reviewed_intraoral)}, facial列表长度: {len(reviewed_facial)}")
    if reviewed_intraoral:
        print(f"[已审核查询] intraoral列表第一张图片ID: {reviewed_intraoral[0].id}")
    if reviewed_facial:
        print(f"[已审核查询] facial列表第一张图片ID: {reviewed_facial[0].id}")
    
    result = {
        'records': reviewed_records,
        'images': reviewed_images,
        'intraoral': reviewed_intraoral,
        'facial': reviewed_facial
    }
    
    print(f"[已审核查询] 返回字典 - intraoral键值长度: {len(result['intraoral'])}, facial键值长度: {len(result['facial'])}")
    
    return result


def get_patient_by_id(patient_id):
    """根据ID获取患者"""
    return Patient.query.get_or_404(patient_id)


def get_oral_image_by_id(image_id):
    """根据ID获取口腔图片"""
    return OralImage.query.get_or_404(image_id)


def get_annotations_by_image_id(image_id):
    """获取指定图片的所有标注"""
    return Annotation.query.filter_by(oral_image_id=image_id).all()


def check_patient_record_id_exists(internal_record_id):
    """检查病历号是否已存在"""
    return Patient.query.filter_by(internal_record_id=internal_record_id).first() is not None

