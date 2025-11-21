"""患者相关业务逻辑服务"""
from app import db
from app.models import Patient, MedicalRecord, MedicalRecordImage, OralImage
from flask import current_app
from werkzeug.utils import secure_filename
import os
import time
import json


def check_and_update_patient_status(patient):
    """检查并更新病人状态"""
    # 检查病历是否完成标注
    medical_completed = False
    if patient.medical_record and patient.medical_record.is_completed:
        medical_completed = True
    
    # 检查所有口腔图片是否都完成标注
    oral_completed = True
    if len(patient.oral_images) == 0:
        oral_completed = False
    else:
        for oral_image in patient.oral_images:
            if not oral_image.is_completed:
                oral_completed = False
                break
    
    # 如果病历和所有口腔图片都完成，标记为已完成
    if medical_completed and oral_completed:
        patient.status = 'completed'
        db.session.commit()
        return True
    # 检查是否有任何标注者（已开始标注但未全部完成）
    elif (patient.medical_record and patient.medical_record.annotator_id) or \
         any(img.annotator_id for img in patient.oral_images):
        patient.status = 'in_progress'
        db.session.commit()
        return False
    
    return False


def check_and_update_patient_review(patient):
    """当所有数据（病历和图片）都审核通过时，将病人状态设置为 reviewed"""
    # 检查病历：如果有病历，必须审核通过
    medical_approved = True
    if patient.medical_record:
        if not (patient.medical_record.is_completed and 
                patient.medical_record.review_status == 'approved'):
            medical_approved = False
            print(f"[患者状态检查] 患者 {patient.id}: 病历未通过审核 (is_completed={patient.medical_record.is_completed}, review_status={patient.medical_record.review_status})")
    else:
        print(f"[患者状态检查] 患者 {patient.id}: 无病历")
    
    # 检查所有图片：如果有图片，所有图片都必须审核通过
    images_approved = True
    if patient.oral_images:
        completed_images = [img for img in patient.oral_images if img.is_completed]
        print(f"[患者状态检查] 患者 {patient.id}: 总图片数={len(patient.oral_images)}, 已完成标注数={len(completed_images)}")
        for img in completed_images:
            if img.review_status != 'approved':
                images_approved = False
                print(f"[患者状态检查] 患者 {patient.id}: 图片 {img.id} 未通过审核 (review_status={img.review_status})")
                break
    else:
        # 如果没有图片，且没有病历，则无法审核通过
        if not patient.medical_record:
            print(f"[患者状态检查] 患者 {patient.id}: 无图片且无病历，无法审核通过")
            return False
        print(f"[患者状态检查] 患者 {patient.id}: 无图片")
    
    # 只有当所有存在的数据都审核通过时，才设置为 reviewed
    if medical_approved and images_approved:
        # 确保至少有一种数据（病历或图片）
        has_data = (patient.medical_record is not None or len(patient.oral_images) > 0)
        if has_data:
            old_status = patient.status
            patient.status = 'reviewed'
            db.session.commit()
            print(f"[患者状态检查] 患者 {patient.id}: 状态从 {old_status} 更新为 reviewed")
            return True
        else:
            print(f"[患者状态检查] 患者 {patient.id}: 无数据，无法设置为 reviewed")
    else:
        print(f"[患者状态检查] 患者 {patient.id}: 未全部通过 (medical_approved={medical_approved}, images_approved={images_approved})")
    
    return False


def create_patient_with_files(patient_data, medical_files, oral_files, facial_frontal_files, 
                              facial_lateral_files, facial_smile_files, uploader_id):
    """创建患者并保存所有文件
    
    Args:
        patient_data: 患者基本信息字典
        medical_files: 病历图片文件列表
        oral_files: 口腔图片文件列表
        facial_frontal_files: 正面照文件列表
        facial_lateral_files: 侧面照文件列表
        facial_smile_files: 微笑照文件列表
        uploader_id: 上传者ID
    
    Returns:
        (patient, medical_record, error_message)
    """
    try:
        # 创建患者记录
        patient = Patient(
            patient_id=patient_data.get('internal_record_id'),
            uploader_id=uploader_id,
            status='pending',
            hospital_name=patient_data.get('hospital_name') or None,
            internal_record_id=patient_data.get('internal_record_id'),
            doctor_name=patient_data.get('doctor_name') or None,
            patient_name=patient_data.get('patient_name') or None,
            gender=patient_data.get('gender') or None,
            age=patient_data.get('age') or None,
            birth_date=patient_data.get('birth_date') or None,
            ethnicity=patient_data.get('ethnicity') or None,
            occupation=patient_data.get('occupation') or None,
            phone=patient_data.get('phone') or None,
            address=patient_data.get('address') or None,
            visit_date=patient_data.get('visit_date') or None
        )
        db.session.add(patient)
        db.session.flush()
        
        # 保存病历图片
        medical_paths = []
        # 确保目录存在
        upload_folder = current_app.config['UPLOAD_FOLDER']
        medical_records_dir = os.path.join(upload_folder, 'medical_records')
        os.makedirs(medical_records_dir, exist_ok=True)
        
        for idx, medical_file in enumerate(medical_files):
            medical_filename = secure_filename(medical_file.filename)
            medical_filename = f"{int(time.time())}_{idx}_{medical_filename}"
            medical_path = os.path.join('uploads', 'medical_records', medical_filename)
            # 使用配置的 UPLOAD_FOLDER 而不是 root_path
            abs_medical_path = os.path.join(upload_folder, 'medical_records', medical_filename)
            
            # 调试信息
            print(f"[上传服务] 保存病历图片: {abs_medical_path}")
            print(f"[上传服务] 目录是否存在: {os.path.exists(medical_records_dir)}")
            
            try:
                medical_file.save(abs_medical_path)
                print(f"[上传服务] ✅ 病历图片保存成功: {abs_medical_path}")
            except Exception as e:
                print(f"[上传服务] ❌ 病历图片保存失败: {abs_medical_path}, 错误: {e}")
                raise
            medical_paths.append(medical_path)
        
        # 创建病历记录
        medical_record = MedicalRecord(
            patient_id=patient.id,
            image_path=medical_paths[0] if medical_paths else ''
        )
        db.session.add(medical_record)
        db.session.flush()
        
        # 创建病历图片记录
        for idx, medical_path in enumerate(medical_paths):
            medical_record_image = MedicalRecordImage(
                medical_record_id=medical_record.id,
                image_path=medical_path,
                image_order=idx
            )
            db.session.add(medical_record_image)
        
        # 保存面部图片
        facial_images_config = [
            ('frontal', facial_frontal_files, '正面照'),
            ('lateral', facial_lateral_files, '侧面照'),
            ('smile', facial_smile_files, '微笑照')
        ]
        
        facial_images_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'facial_images')
        os.makedirs(facial_images_dir, exist_ok=True)
        
        facial_image_ids = []  # 收集所有新创建的面部图片ID
        
        for photo_type, facial_files, label in facial_images_config:
            for idx, facial_file in enumerate(facial_files):
                if facial_file and facial_file.filename:
                    facial_filename = secure_filename(facial_file.filename)
                    facial_filename = f"{int(time.time())}_{photo_type}_{idx}_{facial_filename}"
                    facial_path = os.path.join('uploads', 'facial_images', facial_filename)
                    
                    # 使用配置的 UPLOAD_FOLDER 而不是 root_path
                    abs_facial_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'facial_images', facial_filename)
                    facial_file.save(abs_facial_path)
                    time.sleep(0.01)
                    
                    facial_image = OralImage(
                        patient_id=patient.id,
                        image_path=facial_path,
                        image_type='facial',
                        photo_type=photo_type,
                        ai_processing_status='pending'  # 初始状态为待处理
                    )
                    db.session.add(facial_image)
                    db.session.flush()  # 刷新以获取ID
                    facial_image_ids.append(facial_image.id)
                    print(f"[上传服务] 创建面部图片记录: ID={facial_image.id}, type={photo_type}, path={facial_path}")
        
        # 保存口腔内图片
        oral_images_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'oral_images')
        os.makedirs(oral_images_dir, exist_ok=True)
        
        for oral_file in oral_files:
            oral_filename = secure_filename(oral_file.filename)
            oral_filename = f"{int(time.time())}_{oral_filename}"
            oral_path = os.path.join('uploads', 'oral_images', oral_filename)
            # 使用配置的 UPLOAD_FOLDER 而不是 root_path
            abs_oral_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'oral_images', oral_filename)
            oral_file.save(abs_oral_path)
            time.sleep(0.01)
            
            oral_image = OralImage(
                patient_id=patient.id,
                image_path=oral_path,
                image_type='intraoral',
                photo_type=None
            )
            db.session.add(oral_image)
        
        # 提交事务
        db.session.commit()
        
        # AI识别处理（同步执行以确保可靠性）
        if facial_image_ids:
            print(f"[上传服务] 准备处理 {len(facial_image_ids)} 张面部图片的AI识别")
            print(f"[上传服务] 图片ID列表: {facial_image_ids}")

            try:
                from app.services.facial_ai_service import auto_process_facial_image

                # 同步处理所有面部图片（确保可靠性）
                # 虽然会稍微增加响应时间，但避免了线程问题
                processed_count = 0
                failed_count = 0

                for image_id in facial_image_ids:
                    try:
                        print(f"[上传服务] 处理图片 {image_id}")
                        result = auto_process_facial_image(image_id)
                        if result:
                            print(f"[上传服务] ✅ 图片 {image_id} 处理成功")
                            processed_count += 1
                        else:
                            print(f"[上传服务] ❌ 图片 {image_id} 处理失败")
                            failed_count += 1
                    except Exception as e:
                        print(f"[上传服务] ⚠️ 图片 {image_id} 处理异常: {type(e).__name__}: {str(e)}")
                        failed_count += 1

                print(f"[上传服务] AI识别完成: 成功 {processed_count} 张，失败 {failed_count} 张")

            except Exception as e:
                print(f"[上传服务] ⚠️ AI识别启动失败: {type(e).__name__}: {str(e)}")
                import traceback
                traceback.print_exc()
        
        return patient, medical_record, None
        
    except Exception as e:
        db.session.rollback()
        return None, None, str(e)


def delete_patient(patient):
    """删除患者及其关联数据"""
    try:
        # 删除关联的图片文件
        for oral_image in patient.oral_images:
            # 使用配置的 UPLOAD_FOLDER 构建路径
            image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 
                                    os.path.basename(os.path.dirname(oral_image.image_path)),
                                    os.path.basename(oral_image.image_path))
            if os.path.exists(image_path):
                try:
                    os.remove(image_path)
                except Exception as e:
                    print(f'删除图片文件失败: {image_path}, {e}')
        
        # 删除病历图片文件
        if patient.medical_record:
            for medical_image in patient.medical_record.images:
                # 使用配置的 UPLOAD_FOLDER 构建路径
                image_path = os.path.join(current_app.config['UPLOAD_FOLDER'],
                                        os.path.basename(os.path.dirname(medical_image.image_path)),
                                        os.path.basename(medical_image.image_path))
                if os.path.exists(image_path):
                    try:
                        os.remove(image_path)
                    except Exception as e:
                        print(f'删除病历图片文件失败: {image_path}, {e}')
        
        db.session.delete(patient)
        db.session.commit()
        return True, '删除成功'
    except Exception as e:
        db.session.rollback()
        return False, f'删除失败: {str(e)}'


def create_patient_with_files_from_paths(patient_data, image_paths, uploader_id):
    """从文件路径创建患者（用于测试样例上传）
    
    Args:
        patient_data: 患者基本信息字典
        image_paths: 图片路径字典，格式为 {
            'medical_records': ['path1', 'path2'],
            'facial_frontal': ['path1'],
            'facial_lateral': ['path1'],
            'facial_smile': ['path1'],
            'intraoral': ['path1', 'path2']
        }
        uploader_id: 上传者ID
    
    Returns:
        (patient, medical_record, error_message)
    """
    try:
        # 创建患者记录
        patient = Patient(
            patient_id=patient_data.get('internal_record_id'),
            uploader_id=uploader_id,
            status='pending',
            hospital_name=patient_data.get('hospital_name') or None,
            internal_record_id=patient_data.get('internal_record_id'),
            doctor_name=patient_data.get('doctor_name') or None,
            patient_name=patient_data.get('patient_name') or None,
            gender=patient_data.get('gender') or None,
            age=patient_data.get('age') or None,
            birth_date=patient_data.get('birth_date') or None,
            ethnicity=patient_data.get('ethnicity') or None,
            occupation=patient_data.get('occupation') or None,
            phone=patient_data.get('phone') or None,
            address=patient_data.get('address') or None,
            visit_date=patient_data.get('visit_date') or None
        )
        db.session.add(patient)
        db.session.flush()
        
        # 创建病历记录
        medical_record = None
        if image_paths.get('medical_records'):
            medical_record = MedicalRecord(
                patient_id=patient.id,
                image_path=image_paths['medical_records'][0] if image_paths['medical_records'] else ''
            )
            db.session.add(medical_record)
            db.session.flush()
            
            # 创建病历图片记录
            for idx, medical_path in enumerate(image_paths['medical_records']):
                medical_record_image = MedicalRecordImage(
                    medical_record_id=medical_record.id,
                    image_path=medical_path,
                    image_order=idx
                )
                db.session.add(medical_record_image)
        
        # 创建面部图片记录
        facial_images_config = [
            ('frontal', image_paths.get('facial_frontal', []), '正面照'),
            ('lateral', image_paths.get('facial_lateral', []), '侧面照'),
            ('smile', image_paths.get('facial_smile', []), '微笑照')
        ]
        
        for photo_type, paths, label in facial_images_config:
            for idx, facial_path in enumerate(paths):
                oral_image = OralImage(
                    patient_id=patient.id,
                    image_path=facial_path,
                    image_type='facial',
                    photo_type=photo_type,
                    ai_processing_status='pending'  # 设置为pending，等待自动处理
                )
                db.session.add(oral_image)
        
        # 创建口腔内图片记录
        for idx, intraoral_path in enumerate(image_paths.get('intraoral', [])):
            oral_image = OralImage(
                patient_id=patient.id,
                image_path=intraoral_path,
                image_type='intraoral',
                ai_processing_status='pending'  # 设置为pending，等待自动处理
            )
            db.session.add(oral_image)
        
        db.session.commit()
        
        # 触发AI自动处理（异步）
        from app.services.query_service import get_pending_oral_images
        # 触发处理（通过查询pending图片）
        try:
            pending_images = get_pending_oral_images()
            print(f'[测试样例上传] 已触发AI处理，pending图片数量: {len(pending_images)}')
        except Exception as e:
            print(f'[测试样例上传] 触发AI处理时出错（不影响上传）: {str(e)}')
        
        return patient, medical_record, None
        
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f'[创建患者（从路径）] 错误: {type(e).__name__}: {str(e)}')
        print(f'[创建患者（从路径）] 错误堆栈:\n{error_trace}')
        return None, None, f'创建失败: {str(e)}'
