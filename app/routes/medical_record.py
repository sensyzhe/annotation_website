"""病历相关路由"""
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Patient, MedicalRecord
from app.utils.permissions import require_annotator
import json

medical_record_bp = Blueprint('medical_record', __name__, url_prefix='')


@medical_record_bp.route('/patient/<int:patient_id>/medical_record')
@login_required
def annotate_medical_record(patient_id):
    """病历标注页面"""
    from flask import request
    readonly = request.args.get('readonly', 'false').lower() == 'true'
    
    # 只读模式：允许审核人查看
    if not readonly:
        if not require_annotator():
            from flask import flash, redirect, url_for
            flash('仅标注人或管理员可标注', 'danger')
            return redirect(url_for('main.view_patient', patient_id=patient_id))
    else:
        # 只读模式：检查是否为审核人或管理员
        from app.utils.permissions import require_reviewer
        if not require_reviewer():
            from flask import flash, redirect, url_for
            flash('仅审核人或管理员可查看', 'danger')
            return redirect(url_for('main.review_dashboard'))
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    if not patient.medical_record:
        from flask import flash, redirect, url_for
        flash('该病人没有病历图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id) if not readonly else url_for('main.review_dashboard'))
    
    medical_record = patient.medical_record
    return render_template('medical_record.html', patient=patient, record=medical_record, readonly=readonly)


@medical_record_bp.route('/patient/<int:patient_id>/medical_record/ocr', methods=['GET'])
@login_required
def get_ocr_results(patient_id):
    """获取病历的OCR识别结果"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可查看OCR结果'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    if not patient.medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历图片'}), 404
    
    medical_record = patient.medical_record
    
    # 解析OCR结果
    ocr_results = []
    if medical_record.ocr_results:
        try:
            ocr_results = json.loads(medical_record.ocr_results)
        except Exception as e:
            print(f"[OCR] 解析OCR结果失败: {e}")
            return jsonify({'success': False, 'message': 'OCR结果解析失败'}), 500
    
    # 解析自动填充数据
    auto_filled_data = {}
    if medical_record.auto_filled_data:
        try:
            auto_filled_data = json.loads(medical_record.auto_filled_data)
        except Exception as e:
            print(f"[OCR] 解析自动填充数据失败: {e}")
    
    # 判断处理状态
    status = 'completed'
    
    # 检查OCR结果是否存在
    if not medical_record.ocr_results:
        # OCR结果不存在，检查是否还在处理中
        if medical_record.created_at:
            from datetime import datetime, timedelta
            time_since_created = datetime.utcnow() - medical_record.created_at
            # 如果创建时间在5分钟内，可能还在处理中
            if time_since_created < timedelta(minutes=5):
                status = 'ocr_processing'
            else:
                # 超过5分钟还没有OCR结果，可能处理失败或已完成但结果为空
                status = 'completed'
        else:
            status = 'ocr_processing'
    else:
        # OCR结果存在，解析并检查是否有文字
        ocr_results_list = []
        has_ocr_text = False
        try:
            ocr_results_list = json.loads(medical_record.ocr_results)
            if isinstance(ocr_results_list, list):
                # 检查是否有任何OCR结果包含文字
                has_ocr_text = any(
                    isinstance(r, dict) and r.get('full_text', '').strip()
                    for r in ocr_results_list
                )
        except:
            pass
        
        # OCR已完成（无论是否有文字），检查大模型状态
        llm_status = medical_record.llm_processing_status or 'not_started'
        if llm_status == 'processing':
            status = 'llm_processing'
        elif llm_status == 'failed':
            status = 'llm_failed'
        elif llm_status == 'completed' or medical_record.auto_filled_data:
            status = 'completed'
        elif llm_status == 'not_started':
            # 大模型未开始
            if has_ocr_text:
                # 有OCR文字，检查是否刚完成OCR（可能在等待大模型处理）
                from datetime import datetime, timedelta
                if medical_record.created_at:
                    time_since_created = datetime.utcnow() - medical_record.created_at
                    if time_since_created < timedelta(minutes=2):
                        status = 'llm_processing'
                    else:
                        status = 'llm_failed'
            else:
                # 没有OCR文字，OCR已完成，不需要大模型处理
                status = 'completed'
    
    return jsonify({
        'success': True,
        'ocr_results': ocr_results,
        'has_ocr': len(ocr_results) > 0,
        'auto_filled_data': auto_filled_data,
        'has_auto_filled': len(auto_filled_data) > 0,
        'status': status,
        'llm_status': medical_record.llm_processing_status or 'not_started',
        'llm_log': medical_record.llm_processing_log or ''
    })


@medical_record_bp.route('/patient/<int:patient_id>/medical_record/auto_fill', methods=['POST'])
@login_required
def auto_fill_medical_record(patient_id):
    """使用大模型自动填充病历表单"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可使用自动填充'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    if not patient.medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历图片'}), 404
    
    medical_record = patient.medical_record
    
    # 检查是否有自动填充数据
    if not medical_record.auto_filled_data:
        if not medical_record.ocr_results:
            return jsonify({'success': False, 'message': '暂无OCR结果，无法自动填充'}), 400
        
        try:
            from app.llm_utils import parse_ocr_to_medical_record, format_medical_record_data
            
            ocr_results = json.loads(medical_record.ocr_results)
            all_ocr_text = '\n\n'.join([
                r.get('full_text', '') 
                for r in ocr_results 
                if r.get('full_text')
            ])
            
            if not all_ocr_text:
                return jsonify({'success': False, 'message': 'OCR文本为空，无法自动填充'}), 400
            
            # 调用大模型解析
            parsed_data = parse_ocr_to_medical_record(all_ocr_text)
            if not parsed_data:
                return jsonify({'success': False, 'message': '大模型解析失败'}), 500
            
            # 格式化数据
            formatted_data = format_medical_record_data(parsed_data)
            medical_record.auto_filled_data = json.dumps(formatted_data, ensure_ascii=False)
            db.session.commit()
        except Exception as e:
            print(f"[自动填充] ❌ 生成自动填充数据失败: {e}")
            import traceback
            print(f"[自动填充] 错误堆栈:\n{traceback.format_exc()}")
            return jsonify({'success': False, 'message': f'生成自动填充数据失败: {str(e)}'}), 500
    
    # 解析自动填充数据
    try:
        auto_filled_data = json.loads(medical_record.auto_filled_data)
    except Exception as e:
        return jsonify({'success': False, 'message': '自动填充数据解析失败'}), 500
    
    # 将自动填充数据应用到病历字段（只填充空字段）
    updated_fields = []
    for field, value in auto_filled_data.items():
        if value and hasattr(medical_record, field):
            current_value = getattr(medical_record, field)
            if not current_value:  # 只填充空字段
                setattr(medical_record, field, value)
                updated_fields.append(field)
    
    try:
        db.session.commit()
        return jsonify({
            'success': True,
            'message': f'自动填充成功，已填充 {len(updated_fields)} 个字段',
            'updated_fields': updated_fields,
            'auto_filled_data': auto_filled_data
        })
    except Exception as e:
        db.session.rollback()
        print(f"[自动填充] ❌ 保存失败: {e}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500


@medical_record_bp.route('/patient/<int:patient_id>/medical_record/save', methods=['POST'])
@login_required
def save_medical_record(patient_id):
    """保存病历标注"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可保存病历标注'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    medical_record = patient.medical_record
    
    if not medical_record:
        return jsonify({'success': False, 'message': '病历不存在'}), 404
    
    data = request.json
    
    from app.services.medical_record_service import save_medical_record_data
    success, message = save_medical_record_data(medical_record, data, current_user.id)
    
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 403

