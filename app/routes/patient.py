"""患者管理相关路由"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, copy_current_request_context, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models import Patient, MedicalRecord, MedicalRecordImage, OralImage
from app.utils.permissions import require_annotator, require_uploader
from app.utils.validators import allowed_file
import os
import json
import time
import threading
from datetime import datetime

patient_bp = Blueprint('patient', __name__, url_prefix='')


@patient_bp.route('/patients')
@login_required
def patients():
    """患者列表页面"""
    from app.services.query_service import (
        get_patients_by_uploader,
        get_pending_medical_records,
        get_pending_oral_images,
        group_pending_images_by_patient,
        get_annotations_by_annotator,
        get_rejected_annotations_by_annotator,
        get_approved_annotations_by_annotator,
        get_in_progress_annotations
    )
    
    # 使用服务层函数获取数据
    my_patients = get_patients_by_uploader(current_user.id)
    pending_medical_records = get_pending_medical_records()
    pending_oral_images = get_pending_oral_images()
    pending_patients_list = group_pending_images_by_patient(pending_oral_images)
    
    # 我标注的内容（管理员可以看到所有标注）
    my_annotations = get_annotations_by_annotator(current_user.id, include_all_for_admin=True)
    my_annotated_count = my_annotations['total_count']
    
    # 调试信息
    print(f"[我的标注] 用户 {current_user.id} ({current_user.username}):")
    print(f"  病历: {len(my_annotations['medical_records'])} 条")
    print(f"  所有图片: {len(my_annotations['oral_images'])} 张")
    print(f"  面部图片: {len(my_annotations['facial_images'])} 张")
    print(f"  口腔内图片: {len(my_annotations['intraoral_images'])} 张")
    print(f"  面部患者分组: {len(my_annotations['facial_patients'])} 个")
    print(f"  [DEBUG] my_facial_patients 类型: {type(my_annotations['facial_patients'])}")
    print(f"  [DEBUG] my_intraoral_images 类型: {type(my_annotations['intraoral_images'])}")
    if my_annotations['facial_patients']:
        print(f"  [DEBUG] 第一个面部分组: {my_annotations['facial_patients'][0]}")
    if my_annotations['intraoral_images']:
        print(f"  [DEBUG] 第一张口腔内图片ID: {my_annotations['intraoral_images'][0].id}")
    
    # 被驳回的内容
    rejected = get_rejected_annotations_by_annotator(current_user.id)
    rejected_count = rejected['total_count']
    
    # 调试日志
    print(f"[患者列表] 用户 {current_user.id} ({current_user.username}) 的被驳回标注:")
    print(f"  病历数量: {len(rejected['medical_records'])}")
    print(f"  面部患者分组: {len(rejected.get('facial_patients', []))}")
    print(f"  口腔内患者分组: {len(rejected.get('intraoral_patients', []))}")
    print(f"  总计: {rejected_count}")
    
    # 已通过的内容
    approved = get_approved_annotations_by_annotator(current_user.id)
    
    # 标注中的内容（已保存但未提交）
    in_progress = get_in_progress_annotations(current_user.id)
    in_progress_count = in_progress['total_count']
    
    return render_template('patients.html', 
                         my_patients=my_patients,
                         pending_medical_records=pending_medical_records,
                         pending_oral_images=pending_oral_images,
                         pending_patients_list=pending_patients_list,
                         my_medical_records=my_annotations['medical_records'],
                         my_oral_images=my_annotations['oral_images'],  # 保留向后兼容
                         my_facial_patients=my_annotations['facial_patients'],  # 按患者分组的面部标注
                         my_intraoral_images=my_annotations['intraoral_images'],  # 保留向后兼容
                         my_intraoral_patients=my_annotations.get('intraoral_patients', []),  # 按患者分组的口腔内标注
                         my_annotated_count=my_annotated_count,
                         rejected_medical_records=rejected['medical_records'],
                         rejected_facial_patients=rejected.get('facial_patients', []),
                         rejected_intraoral_patients=rejected.get('intraoral_patients', []),
                         rejected_oral_images=rejected.get('oral_images', []),  # 保留向后兼容
                         rejected_count=rejected_count,
                         approved_medical_records=approved['medical_records'],
                         approved_facial_patients=approved.get('facial_patients', []),
                         approved_intraoral_patients=approved.get('intraoral_patients', []),
                         approved_oral_images=approved.get('oral_images', []),  # 保留向后兼容
                         in_progress_medical_records=in_progress['medical_records'],
                         in_progress_facial_patients=in_progress.get('facial_patients', []),
                         in_progress_intraoral_patients=in_progress.get('intraoral_patients', []),
                         in_progress_oral_images=in_progress.get('oral_images', []),
                         in_progress_count=in_progress_count)


@patient_bp.route('/patient/<int:patient_id>')
@login_required
def view_patient(patient_id):
    """查看患者详情"""
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    return render_template('patient_detail.html', patient=patient)


@patient_bp.route('/patient/create', methods=['POST'])
@login_required
def create_patient():
    """创建患者（上传病历和图片）"""
    print(f"[上传] ========== 收到上传请求 ==========")
    print(f"[上传] 请求方法: {request.method}")
    print(f"[上传] Content-Type: {request.content_type}")
    print(f"[上传] request.form keys: {list(request.form.keys())}")
    print(f"[上传] request.files keys: {list(request.files.keys())}")
    
    if not require_uploader():
        return jsonify({'success': False, 'message': '仅上传者或管理员可上传'}), 403
    
    try:
        # 获取基本信息
        hospital_name = request.form.get('hospital_name', '').strip()
        internal_record_id = request.form.get('internal_record_id', '').strip()
        doctor_name = request.form.get('doctor_name', '').strip()
        patient_name = request.form.get('patient_name', '').strip()
        gender = request.form.get('gender', '').strip()
        age = request.form.get('age', '').strip()
        birth_date = request.form.get('birth_date', '').strip()
        ethnicity = request.form.get('ethnicity', '').strip()
        occupation = request.form.get('occupation', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        visit_date = request.form.get('visit_date', '').strip()
        
        # 检查病历号是否已存在
        if not internal_record_id:
            print(f"[上传] 错误：病历号为空")
            return jsonify({'success': False, 'message': '请输入院内病历号'}), 400
        
        # 检查病历号是否已存在（刷新session确保获取最新数据）
        from app.services.query_service import check_patient_record_id_exists
        db.session.expire_all()
        if check_patient_record_id_exists(internal_record_id):
            print(f"[上传] 错误：病历号 '{internal_record_id}' 已存在")
            return jsonify({'success': False, 'message': f'病历号 "{internal_record_id}" 已存在，请使用其他病历号'}), 400
        
        # 检查文件
        print(f"[上传] 检查上传的文件...")
        print(f"[上传] request.files keys: {list(request.files.keys())}")
        
        if 'medical_images' not in request.files:
            print(f"[上传] 错误：缺少medical_images字段")
            return jsonify({'success': False, 'message': '请选择病历图片'}), 400
        
        if 'oral_images' not in request.files:
            print(f"[上传] 错误：缺少oral_images字段")
            return jsonify({'success': False, 'message': '请选择口腔图片'}), 400
        
        medical_files = request.files.getlist('medical_images')
        oral_files = request.files.getlist('oral_images')
        
        # 获取面部图片（支持多张）
        facial_frontal_files = request.files.getlist('facial_frontal')
        facial_lateral_files = request.files.getlist('facial_lateral')
        facial_smile_files = request.files.getlist('facial_smile')
        
        # 过滤掉空文件
        facial_frontal_files = [f for f in facial_frontal_files if f.filename]
        facial_lateral_files = [f for f in facial_lateral_files if f.filename]
        facial_smile_files = [f for f in facial_smile_files if f.filename]
        
        total_facial = len(facial_frontal_files) + len(facial_lateral_files) + len(facial_smile_files)
        
        print(f"[上传] 获取到文件列表 - 病历: {len(medical_files)}个, 口腔: {len(oral_files)}个, 面部: {total_facial}个")
        
        # 过滤掉空文件
        medical_files = [f for f in medical_files if f.filename]
        oral_files = [f for f in oral_files if f.filename]
        
        print(f"[上传] 过滤后 - 病历: {len(medical_files)}个, 口腔: {len(oral_files)}个")
        
        if len(medical_files) == 0:
            print(f"[上传] 错误：病历图片为空")
            return jsonify({'success': False, 'message': '请至少上传一张病历图片'}), 400
        
        if len(oral_files) == 0:
            print(f"[上传] 错误：口腔图片为空")
            return jsonify({'success': False, 'message': '请至少上传一张口腔图片'}), 400
        
        # 检查文件格式
        invalid_medical = [f.filename for f in medical_files if not allowed_file(f.filename)]
        if invalid_medical:
            print(f"[上传] 错误：病历图片格式不支持: {invalid_medical}")
            return jsonify({'success': False, 'message': f'病历图片格式不支持: {", ".join(invalid_medical)}'}), 400
        
        invalid_oral = [f.filename for f in oral_files if not allowed_file(f.filename)]
        if invalid_oral:
            print(f"[上传] 错误：口腔图片格式不支持: {invalid_oral}")
            return jsonify({'success': False, 'message': f'口腔图片格式不支持: {", ".join(invalid_oral)}'}), 400
        
        print(f"[上传] 验证通过，开始处理，病历号: {internal_record_id}")
        
        # 准备患者数据
        patient_data = {
            'hospital_name': hospital_name,
            'internal_record_id': internal_record_id,
            'doctor_name': doctor_name,
            'patient_name': patient_name,
            'gender': gender,
            'age': age,
            'birth_date': birth_date,
            'ethnicity': ethnicity,
            'occupation': occupation,
            'phone': phone,
            'address': address,
            'visit_date': visit_date
        }
        
        # 使用服务层创建患者
        from app.services.patient_service import create_patient_with_files
        patient, medical_record, error = create_patient_with_files(
            patient_data, medical_files, oral_files,
            facial_frontal_files, facial_lateral_files, facial_smile_files,
            current_user.id
        )
        
        if error:
            print(f"[上传] 创建患者失败: {error}")
            return jsonify({'success': False, 'message': f'创建患者失败: {error}'}), 500
        
        print(f"[上传] 完成！病人ID: {patient.id}, 病历ID: {medical_record.id}")
        
        # 后台异步执行OCR识别（不阻塞上传响应）
        def background_ocr_task(record_id, image_paths_list):
            """后台OCR任务"""
            print(f"[OCR后台任务] ========== 任务开始 ==========")
            print(f"[OCR后台任务] 病历ID: {record_id}, 图片数量: {len(image_paths_list)}")
            print(f"[OCR后台任务] 图片路径列表: {image_paths_list}")
            try:
                with current_app.app_context():
                    print(f"[OCR后台任务] ✅ 应用上下文已获取")
                    from app.models import MedicalRecord
                    from app.ocr_utils import extract_text_from_image
                    
                    record = MedicalRecord.query.get(record_id)
                    if not record:
                        print(f"[OCR后台任务] ⚠️ 病历记录不存在: {record_id}")
                        return
                    
                    ocr_results = []
                    # 使用配置的 UPLOAD_FOLDER 构建路径
                    upload_folder = current_app.config['UPLOAD_FOLDER']
                    
                    for idx, medical_path in enumerate(image_paths_list):
                        # medical_path 格式: uploads/medical_records/filename.png
                        # 需要提取子目录和文件名
                        path_parts = medical_path.split(os.sep)
                        if len(path_parts) >= 2:
                            subdir = path_parts[1]  # medical_records
                            filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                            abs_medical_path = os.path.join(upload_folder, subdir, filename)
                        else:
                            abs_medical_path = os.path.join(upload_folder, os.path.basename(medical_path))
                        
                        if not os.path.exists(abs_medical_path):
                            print(f"[OCR后台任务] ⚠️ 图片文件不存在: {abs_medical_path}")
                            ocr_results.append({
                                'image_index': idx + 1,
                                'image_path': medical_path,
                                'error': '图片文件不存在'
                            })
                            continue
                        
                        print(f"[OCR后台任务] 准备OCR识别第{idx+1}张图片: {abs_medical_path}")
                        try:
                            texts, full_text = extract_text_from_image(abs_medical_path)
                            
                            if full_text:
                                ocr_results.append({
                                    'image_index': idx + 1,
                                    'image_path': medical_path,
                                    'text_count': len(texts),
                                    'full_text': full_text,
                                    'all_texts': texts,
                                })
                                print(f"[OCR后台任务] ✅ 第{idx+1}张图片OCR识别完成: {len(texts)}行文字")
                            else:
                                print(f"[OCR后台任务] ⚠️ 第{idx+1}张图片OCR未识别到文字")
                                ocr_results.append({
                                    'image_index': idx + 1,
                                    'image_path': medical_path,
                                    'text_count': 0,
                                    'full_text': '',
                                    'all_texts': [],
                                })
                        except Exception as ocr_error:
                            print(f"[OCR后台任务] ❌ 第{idx+1}张图片OCR识别失败: {type(ocr_error).__name__}: {ocr_error}")
                            import traceback
                            print(f"[OCR后台任务] OCR错误堆栈:\n{traceback.format_exc()}")
                            ocr_results.append({
                                'image_index': idx + 1,
                                'image_path': medical_path,
                                'error': f'OCR识别失败: {str(ocr_error)[:100]}'
                            })
                    
                    # 保存OCR结果到数据库
                    try:
                        record.ocr_results = json.dumps(ocr_results, ensure_ascii=False)
                        db.session.commit()
                        print(f"[OCR后台任务] ✅ OCR结果已保存到病历ID: {record_id}, 共{len(ocr_results)}张图片")
                        
                        # OCR完成后，自动调用大模型处理
                        if ocr_results and any(r.get('full_text') for r in ocr_results):
                            print(f"[OCR后台任务] 🚀 开始调用大模型处理OCR文本...")
                            
                            # 更新处理状态
                            record.llm_processing_status = 'processing'
                            record.llm_processing_log = '开始调用大模型API...'
                            db.session.commit()
                            
                            try:
                                from app.llm_utils import parse_ocr_to_medical_record, format_medical_record_data
                                
                                # 合并所有图片的OCR文本
                                all_ocr_text = '\n\n'.join([
                                    r.get('full_text', '') 
                                    for r in ocr_results 
                                    if r.get('full_text')
                                ])
                                
                                if all_ocr_text:
                                    # 更新日志
                                    record.llm_processing_log = f'OCR文本已合并（{len(all_ocr_text)}字符），正在调用大模型解析...'
                                    db.session.commit()
                                    
                                    # 调用大模型解析
                                    parsed_data = parse_ocr_to_medical_record(all_ocr_text)
                                    
                                    if parsed_data:
                                        # 更新日志
                                        record.llm_processing_log = '大模型解析完成，正在格式化数据...'
                                        db.session.commit()
                                        
                                        # 格式化数据
                                        formatted_data = format_medical_record_data(parsed_data)
                                        
                                        # 更新日志
                                        record.llm_processing_log = f'数据格式化完成，正在填充到表单（{len(formatted_data)}个字段）...'
                                        db.session.commit()
                                        
                                        # 保存自动填充结果
                                        record.auto_filled_data = json.dumps(formatted_data, ensure_ascii=False)
                                        
                                        # 自动填充到病历字段（只填充空字段）
                                        updated_fields = []
                                        for field, value in formatted_data.items():
                                            if value:
                                                # 检查字段是否在数据库中
                                                if hasattr(record, field):
                                                    current_value = getattr(record, field)
                                                    if not current_value:  # 只填充空字段
                                                        # 确保列表和字典类型转换为JSON字符串
                                                        if isinstance(value, (list, dict)):
                                                            value = json.dumps(value, ensure_ascii=False)
                                                        setattr(record, field, value)
                                                        updated_fields.append(field)
                                                # 如果字段不在数据库中，但存储在 JSON 中，也需要记录（用于前端填充）
                                                elif field in ['eo_frontal', 'eo_frontal_detail', 'eo_profile', 'eo_lip', 'eo_lip_mm',
                                                              'eo_mentolabial', 'eo_mentolabial_fossa', 'eo_lip_teeth_static',
                                                              'eo_lip_teeth_static_mm', 'eo_lip_teeth_dynamic', 'eo_lip_teeth_dynamic_mm',
                                                              'tmj_tenderness', 'tmj_tenderness_site', 'tmj_tenderness_degree',
                                                              'tmj_mouth_open', 'tmj_mouth_type', 'tmj_mouth_side', 'tmj_mouth_distance',
                                                              'tmj_click', 'tmj_click_side', 'tmj_click_time', 'tmj_click_nature']:
                                                    # 这些字段存储在 facial_examination JSON 中，记录用于前端填充
                                                    updated_fields.append(field)
                                        
                                        # 更新状态
                                        record.llm_processing_status = 'completed'
                                        record.llm_processing_log = f'✅ 自动填充完成，已填充 {len(updated_fields)} 个字段: {", ".join(updated_fields)}'
                                        
                                        db.session.commit()
                                        print(f"[OCR后台任务] ✅ 大模型自动填充完成，已填充 {len(updated_fields)} 个字段: {', '.join(updated_fields)}")
                                    else:
                                        record.llm_processing_status = 'failed'
                                        record.llm_processing_log = '❌ 大模型解析失败，未生成自动填充数据'
                                        db.session.commit()
                                        print(f"[OCR后台任务] ⚠️ 大模型解析失败，未生成自动填充数据")
                                else:
                                    record.llm_processing_status = 'failed'
                                    record.llm_processing_log = '❌ OCR文本为空，跳过大模型处理'
                                    db.session.commit()
                                    print(f"[OCR后台任务] ⚠️ OCR文本为空，跳过大模型处理")
                            except Exception as llm_error:
                                record.llm_processing_status = 'failed'
                                record.llm_processing_log = f'❌ 大模型处理失败: {type(llm_error).__name__}: {str(llm_error)[:200]}'
                                db.session.commit()
                                print(f"[OCR后台任务] ⚠️ 大模型处理失败: {type(llm_error).__name__}: {llm_error}")
                                import traceback
                                print(f"[OCR后台任务] 大模型错误堆栈:\n{traceback.format_exc()}")
                                # 大模型处理失败不影响OCR结果保存
                                db.session.rollback()
                                # 重新保存OCR结果（因为rollback了）
                                record.ocr_results = json.dumps(ocr_results, ensure_ascii=False)
                                record.llm_processing_status = 'failed'
                                record.llm_processing_log = f'❌ 处理失败: {type(llm_error).__name__}'
                                db.session.commit()
                    except Exception as save_error:
                        db.session.rollback()
                        print(f"[OCR后台任务] ❌ 保存OCR结果失败: {save_error}")
                        import traceback
                        print(f"[OCR后台任务] 保存错误堆栈:\n{traceback.format_exc()}")
                        
            except Exception as e:
                print(f"[OCR后台任务] ❌ 后台OCR任务出错: {type(e).__name__}: {e}")
                import traceback
                print(f"[OCR后台任务] 错误堆栈:\n{traceback.format_exc()}")
            finally:
                print(f"[OCR后台任务] ========== 任务结束 ==========")
        
        # 启动后台OCR任务
        print(f"[上传] 准备启动OCR后台任务，病历ID: {medical_record.id}, 图片数量: {len(medical_paths)}")
        try:
            from flask import copy_current_request_context
            ocr_thread = threading.Thread(
                target=copy_current_request_context(background_ocr_task),
                args=(medical_record.id, medical_paths),
                daemon=False  # 改为False，确保线程不会在主进程退出时被终止
            )
            ocr_thread.start()
            print(f"[上传] ✅ 后台OCR任务已启动（线程ID: {ocr_thread.ident}, 线程名: {ocr_thread.name}），不阻塞上传响应")
        except Exception as thread_error:
            print(f"[上传] ❌ 启动OCR线程失败: {type(thread_error).__name__}: {thread_error}")
            import traceback
            print(f"[上传] 线程启动错误堆栈:\n{traceback.format_exc()}")
            # 如果线程启动失败，尝试同步执行（作为后备方案）
            print(f"[上传] ⚠️ 尝试同步执行OCR任务作为后备方案...")
            try:
                background_ocr_task(medical_record.id, medical_paths)
            except Exception as sync_error:
                print(f"[上传] ❌ 同步执行OCR任务也失败: {type(sync_error).__name__}: {sync_error}")
        
        response_data = {
            'success': True,
            'message': f'成功添加病人 #{patient.id}，OCR识别正在后台进行中...',
            'patient_id': patient.id
        }
        print(f"[上传] 准备返回响应: {response_data}")
        return jsonify(response_data)
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"[上传] ========== 捕获异常 ==========")
        print(f"[上传] 错误类型: {type(e).__name__}")
        print(f"[上传] 错误消息: {str(e)}")
        print(f"[上传] 错误堆栈:\n{error_trace}")
        
        try:
            db.session.rollback()
        except:
            pass
        
        error_message = f'上传失败：{str(e)}'
        print(f"[上传] 返回错误响应: {error_message}")
        return jsonify({'success': False, 'message': error_message}), 500


@patient_bp.route('/patient/<int:patient_id>/delete', methods=['POST'])
@login_required
def delete_patient(patient_id):
    """删除患者"""
    patient = Patient.query.get_or_404(patient_id)
    
    # 只有上传者或管理员可以删除
    if patient.uploader_id != current_user.id and not current_user.is_admin():
        return jsonify({'success': False, 'message': '无权删除此患者'}), 403
    
    try:
        # 删除文件（在删除数据库记录之前）
        upload_folder = current_app.config['UPLOAD_FOLDER']
        
        if patient.medical_record:
            from app.models import MedicalRecordImage
            medical_images = MedicalRecordImage.query.filter_by(medical_record_id=patient.medical_record.id).all()
            for img in medical_images:
                # img.image_path 格式: uploads/medical_records/filename.png
                path_parts = img.image_path.split(os.sep)
                if len(path_parts) >= 2:
                    subdir = path_parts[1]  # medical_records
                    filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                    img_path = os.path.join(upload_folder, subdir, filename)
                else:
                    img_path = os.path.join(upload_folder, os.path.basename(img.image_path))
                if os.path.exists(img_path):
                    try:
                        os.remove(img_path)
                    except Exception as e:
                        print(f'删除病历图片文件失败: {img_path}, {e}')
        
        # 删除口腔图片文件
        for oral_image in patient.oral_images:
            # oral_image.image_path 格式: uploads/oral_images/filename.png 或 uploads/facial_images/filename.png
            path_parts = oral_image.image_path.split(os.sep)
            if len(path_parts) >= 2:
                subdir = path_parts[1]  # oral_images 或 facial_images
                filename = path_parts[2] if len(path_parts) > 2 else path_parts[1]
                img_path = os.path.join(upload_folder, subdir, filename)
            else:
                img_path = os.path.join(upload_folder, os.path.basename(oral_image.image_path))
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                except Exception as e:
                    print(f'删除口腔图片文件失败: {img_path}, {e}')
        
        # 删除面部标注记录（在删除患者之前）
        from app.models import FacialAnnotation
        facial_annotation = FacialAnnotation.query.filter_by(patient_id=patient_id).first()
        if facial_annotation:
            db.session.delete(facial_annotation)
            print(f'[删除] 已删除面部标注记录: id={facial_annotation.id}')
        
        # 删除数据库记录（级联删除会处理关联记录）
        db.session.delete(patient)
        db.session.commit()
        return jsonify({'success': True, 'message': '患者已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'删除失败: {str(e)}'}), 500

