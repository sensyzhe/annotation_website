"""标注相关路由"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from app import db
from app.models import Patient, OralImage, Annotation, FacialAnnotation
from app.utils.permissions import require_annotator
from app.services.annotation_service import (
    save_oral_annotations,
    complete_oral_image,
    complete_medical_record,
    save_facial_annotations,
    get_facial_annotations,
    complete_facial_annotations
)
import json

annotation_bp = Blueprint('annotation', __name__, url_prefix='')


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>')
@login_required
def annotate_oral_image(patient_id, image_id):
    """标注单张口腔内图片（重定向到统一标注页面）"""
    from app.services.query_service import get_patient_by_id, get_oral_image_by_id
    patient = get_patient_by_id(patient_id)
    oral_image = get_oral_image_by_id(image_id)
    
    if oral_image.image_type != 'intraoral':
        flash('该图片不是口腔内图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    # 重定向到统一标注页面
    return redirect(url_for('main.annotate_oral_unified', patient_id=patient_id))


@annotation_bp.route('/patient/<int:patient_id>/oral_annotation', methods=['GET'])
@login_required
def annotate_oral_unified(patient_id):
    """统一口腔内图片标注页面"""
    if not require_annotator():
        flash('仅标注人或管理员可标注', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    
    # 获取所有口腔内图片
    intraoral_images = [img for img in patient.oral_images if img.image_type == 'intraoral']
    if not intraoral_images:
        flash('该病人没有口腔内图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    # 使用第一张图片作为默认显示的图片（兼容oral_image_new.html模板）
    oral_image = intraoral_images[0] if intraoral_images else None
    if not oral_image:
        flash('该病人没有口腔内图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    return render_template('oral_image_new.html', patient=patient, oral_image=oral_image, oral_images=intraoral_images, intraoral_images=intraoral_images)


@annotation_bp.route('/patient/<int:patient_id>/facial_annotation', methods=['GET'])
@login_required
def annotate_facial_unified(patient_id):
    """统一面部图片标注页面"""
    if not require_annotator():
        flash('仅标注人或管理员可标注', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    
    # 获取所有面部图片
    facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
    if not facial_images:
        flash('该病人没有面部图片', 'danger')
        return redirect(url_for('main.view_patient', patient_id=patient_id))
    
    # 检查是否有正在AI识别中的图片
    processing_images = [img for img in facial_images if img.ai_processing_status in ['processing', 'pending']]
    if processing_images:
        processing_info = []
        for img in processing_images:
            photo_type = '正面照' if img.photo_type == 'frontal' else ('侧面照' if img.photo_type == 'lateral' else '微笑照')
            status_text = 'AI识别中' if img.ai_processing_status == 'processing' else '等待AI识别'
            processing_info.append(f'{photo_type}（{status_text}）')
        
        flash(f'以下图片正在AI识别中，请等待识别完成后再进行标注：{", ".join(processing_info)}', 'info')
    
    return render_template('facial_annotation_unified.html', patient=patient, facial_images=facial_images)


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations', methods=['GET'])
@login_required
def get_annotations(patient_id, image_id):
    """获取口腔图片标注数据（旧版接口，兼容）"""
    from app.services.query_service import get_oral_image_by_id, get_annotations_by_image_id
    oral_image = get_oral_image_by_id(image_id)
    annotations = get_annotations_by_image_id(image_id)
    
    return jsonify({
        'success': True,
        'annotations': [{
            'id': ann.id,
            'annotation_type': ann.annotation_type,
            'tooth_position': ann.tooth_position,
            'points': json.loads(ann.points) if ann.points else [],
            'color': ann.color,
            'attributes': json.loads(ann.attributes) if ann.attributes else {},
            'notes': ann.notes
        } for ann in annotations]
    })


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations_v2', methods=['GET'])
@login_required
def get_oral_annotations(patient_id, image_id):
    """获取口腔图片标注数据（新版）"""
    from app.services.query_service import get_oral_image_by_id, get_annotations_by_image_id
    oral_image = get_oral_image_by_id(image_id)
    annotations = get_annotations_by_image_id(image_id)
    
    return jsonify({
        'success': True,
        'annotations': [{
            'annotation_type': ann.annotation_type,
            'tooth_position': ann.tooth_position,
            'points': json.loads(ann.points) if ann.points else [],
            'color': ann.color,
            'attributes': json.loads(ann.attributes) if ann.attributes else {},
            'notes': ann.notes
        } for ann in annotations]
    })


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations', methods=['POST'])
@login_required
def save_annotations(patient_id, image_id):
    """保存口腔图片标注数据（旧版，兼容）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可保存图片标注'}), 403
    
    from app.services.query_service import get_oral_image_by_id
    from app.services.annotation_service import save_oral_annotations
    
    oral_image = get_oral_image_by_id(image_id)
    data = request.json
    annotations_data = data.get('annotations', [])
    
    # 兼容旧格式，转换为新格式
    formatted_annotations = []
    for ann_data in annotations_data:
        if 'annotation_type' in ann_data:
            formatted_annotations.append(ann_data)
        else:
            # 旧格式（lesion_type）转换为新格式
            formatted_annotations.append({
                'annotation_type': 'tooth_disease',
                'points': ann_data.get('points', []),
                'color': ann_data.get('color'),
                'attributes': {'lesion_type': ann_data.get('lesion_type', '')},
                'notes': ann_data.get('notes', '')
            })
    
    success, message = save_oral_annotations(oral_image, formatted_annotations, current_user.id)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 403


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>/facial_annotations', methods=['GET'])
@login_required
def get_facial_annotations(patient_id, image_id):
    """获取面部图片标注数据（兼容旧接口，从统一格式中提取）"""
    from app.services.query_service import get_oral_image_by_id
    oral_image = get_oral_image_by_id(image_id)
    
    if oral_image.image_type != 'facial':
        return jsonify({'success': False, 'message': '不是面部图片'}), 400
    
    patient = oral_image.patient
    result = get_facial_annotations(patient)
    
    # 从统一格式中提取对应photo_type的数据
    photo_type = oral_image.photo_type
    if photo_type and photo_type in result['annotations']:
        annotation_data = result['annotations'][photo_type]
        return jsonify({
            'success': True,
            'annotation': {
                'landmark_points': annotation_data.get('landmark_points', []),
                'annotation_data': annotation_data.get('annotation_data', {}),
                'notes': result['notes']
            }
        })
    else:
        return jsonify({
            'success': True,
            'annotation': {
                'landmark_points': [],
                'annotation_data': {},
                'notes': ''
            }
        })


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>/annotations_v2', methods=['POST'])
@login_required
def save_oral_annotations_route(patient_id, image_id):
    """保存口腔图片标注数据（新版）"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可保存图片标注'}), 403
    
    from app.services.query_service import get_oral_image_by_id
    oral_image = get_oral_image_by_id(image_id)
    data = request.json
    annotations_data = data.get('annotations', [])
    
    success, message = save_oral_annotations(oral_image, annotations_data, current_user.id)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 403


@annotation_bp.route('/patient/<int:patient_id>/oral_image/<int:image_id>/complete', methods=['POST'])
@login_required
def complete_oral_image_route(patient_id, image_id):
    """完成口腔图片标注"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可完成图片标注'}), 403
    
    from app.services.query_service import get_oral_image_by_id
    oral_image = get_oral_image_by_id(image_id)
    data = request.json
    annotations_data = data.get('annotations') if data else None
    
    success, message = complete_oral_image(oral_image, current_user.id, annotations_data)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 403


@annotation_bp.route('/patient/<int:patient_id>/medical_record/complete', methods=['POST'])
@login_required
def complete_medical_record_route(patient_id):
    """完成病历标注"""
    patient = Patient.query.get_or_404(patient_id)
    medical_record = patient.medical_record
    
    if not medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历'}), 404
    
    success, message = complete_medical_record(medical_record, current_user.id)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 403


@annotation_bp.route('/patient/<int:patient_id>/facial_annotations_unified', methods=['GET'])
@login_required
def get_facial_annotations_unified_route(patient_id):
    """获取统一面部图片标注数据"""
    try:
        from app.services.query_service import get_patient_by_id
        patient = get_patient_by_id(patient_id)
        result = get_facial_annotations(patient)
        
        print(f"[API] 获取面部标注 - patient_id={patient_id}, result keys: {list(result.keys())}")
        
        # 返回数据（只使用新格式）
        annotations_by_image = result.get('annotations_by_image', {})
        print(f"[API] 返回数据，keys: {list(annotations_by_image.keys()) if isinstance(annotations_by_image, dict) else 'not dict'}")
        
        response_data = {
            'success': True,
            'annotations_by_image': annotations_by_image,
            'notes': result.get('notes', '')
        }
        
        return jsonify(response_data)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"[加载面部标注] 错误: {type(e).__name__}: {str(e)}")
        print(f"[加载面部标注] 错误堆栈:\n{error_trace}")
        return jsonify({
            'success': False,
            'message': f'加载失败: {str(e)}',
            'annotations_by_image': {},
            'notes': ''
        }), 500


@annotation_bp.route('/patient/<int:patient_id>/facial_annotations_unified', methods=['POST'])
@login_required
def save_facial_annotations_unified_route(patient_id):
    """保存统一面部图片标注数据"""
    try:
        if not require_annotator():
            return jsonify({'success': False, 'message': '仅标注人或管理员可保存面部标注'}), 403
        
        from app.services.query_service import get_patient_by_id
        patient = get_patient_by_id(patient_id)
        
        # 检查是否有面部图片
        facial_images = [img for img in patient.oral_images if img.image_type == 'facial']
        if not facial_images:
            return jsonify({'success': False, 'message': '该病人没有面部图片'}), 400
        
        if not request.is_json:
            return jsonify({'success': False, 'message': '请求格式错误，需要JSON数据'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '请求数据为空'}), 400
        
        # 只支持新格式（按图片ID）
        annotations_by_image = data.get('annotations_by_image', {})
        notes = data.get('notes', '')
        
        print(f"[保存面部标注API] 收到数据 - patient_id={patient_id}")
        print(f"[保存面部标注API] annotations_by_image keys: {list(annotations_by_image.keys()) if isinstance(annotations_by_image, dict) else 'not dict'}")
        print(f"[保存面部标注API] annotations_by_image内容预览: {str(annotations_by_image)[:300]}")
        
        # 检查是否为空（允许空数据，可能是用户清空了所有标注）
        if not annotations_by_image:
            print(f"[保存面部标注API] 警告：annotations_by_image为空！")
            # 仍然保存，可能是用户清空了所有标注
            annotations_by_image = {}
        
        success, message = save_facial_annotations(patient, 
                                                   annotations_by_image=annotations_by_image if annotations_by_image else None,
                                                   notes=notes)
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'message': message}), 500
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f"[面部标注保存] 错误: {type(e).__name__}: {str(e)}")
        print(f"[面部标注保存] 错误堆栈:\n{error_trace}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500


@annotation_bp.route('/patient/<int:patient_id>/facial_annotation/complete', methods=['POST'])
@login_required
def complete_facial_annotations_route(patient_id):
    """完成面部图片标注"""
    if not require_annotator():
        return jsonify({'success': False, 'message': '仅标注人或管理员可完成标注'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    success, message = complete_facial_annotations(patient, current_user.id)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 500

