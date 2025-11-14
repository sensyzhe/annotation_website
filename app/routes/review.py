"""审核相关路由"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import or_
from collections import defaultdict
from app import db
from app.models import Patient, MedicalRecord, OralImage
from app.utils.permissions import require_reviewer
from app.services.review_service import (
    review_medical_record,
    review_oral_image,
    review_oral_annotations_unified,
    review_facial_annotations_unified
)

review_bp = Blueprint('review', __name__, url_prefix='')


@review_bp.route('/review')
@login_required
def review_dashboard():
    if not require_reviewer():
        flash('只有审核人或管理员可以访问审核页面', 'danger')
        return redirect(url_for('main.index'))
    
    from app.services.query_service import get_pending_review_items, get_reviewed_items
    
    # 使用服务层函数获取数据
    pending = get_pending_review_items()
    reviewed = get_reviewed_items()
    
    return render_template('review.html',
                           pending_records=pending['records'],
                           pending_images=pending['images'],
                           pending_intraoral_by_patient=pending['intraoral_by_patient'],
                           pending_facial_by_patient=pending['facial_by_patient'],
                           reviewed_records=reviewed['records'],
                           reviewed_images=reviewed['images'],
                           reviewed_intraoral=reviewed['intraoral'],
                           reviewed_facial=reviewed['facial'])


@review_bp.route('/medical_record/<int:patient_id>/review', methods=['POST'])
@login_required
def review_medical_record_route(patient_id):
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    record = patient.medical_record
    if not record:
        return jsonify({'success': False, 'message': '病历不存在'}), 404
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    
    success, message = review_medical_record(record, action, notes)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 400


@review_bp.route('/oral_image/<int:image_id>/review', methods=['POST'])
@login_required
def review_oral_image_route(image_id):
    """审核单张口腔内图片（兼容旧接口）"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    
    from app.services.query_service import get_oral_image_by_id
    image = get_oral_image_by_id(image_id)
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    
    success, message = review_oral_image(image, action, notes)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 400


@review_bp.route('/patient/<int:patient_id>/oral_annotation/review', methods=['POST'])
@login_required
def review_oral_annotations_unified_route(patient_id):
    """统一审核口腔内图片标注"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    
    success, message = review_oral_annotations_unified(patient, action, notes)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 400


@review_bp.route('/patient/<int:patient_id>/facial_annotation/review', methods=['POST'])
@login_required
def review_facial_annotations_unified_route(patient_id):
    """统一审核面部图片标注"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    action = (request.json or {}).get('action')
    notes = (request.json or {}).get('notes', '')
    
    success, message = review_facial_annotations_unified(patient, action, notes)
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 400


@review_bp.route('/api/patient/<int:patient_id>/medical_record', methods=['GET'])
@login_required
def get_medical_record_for_review(patient_id):
    """获取病历数据用于审核预览"""
    if not require_reviewer():
        return jsonify({'success': False, 'message': '无审核权限'}), 403
    
    from app.services.query_service import get_patient_by_id
    patient = get_patient_by_id(patient_id)
    
    if not patient.medical_record:
        return jsonify({'success': False, 'message': '该病人没有病历'}), 404
    
    record = patient.medical_record
    
    # 构建病历数据（包含所有字段）
    import json
    record_data = {
        'id': record.id,
        'patient_id': record.patient_id,
        # 基本信息（新字段）
        'hospital_name': record.hospital_name,
        'internal_record_id': record.internal_record_id,
        'doctor_name': record.doctor_name,
        'patient_name': record.patient_name,
        'gender': record.gender,
        'age': record.age,
        'birth_date': record.birth_date,
        'ethnicity': record.ethnicity,
        'occupation': record.occupation,
        'phone': record.phone,
        'address': record.address,
        'visit_date': record.visit_date,
        # 主诉
        'chief_complaint': record.chief_complaint,
        'disease_duration': record.disease_duration,
        # 现病史（JSON格式）
        'present_illness': json.loads(record.present_illness) if record.present_illness else None,
        # 既往史（JSON格式）
        'past_history': json.loads(record.past_history) if record.past_history else None,
        # 家族史（JSON格式）
        'family_history': json.loads(record.family_history) if record.family_history else None,
        # 原有字段
        'oral_hygiene': record.oral_hygiene,
        'periodontal': record.periodontal,
        'dental_caries': record.dental_caries,
        'retained_deciduous_teeth': record.retained_deciduous_teeth,
        'early_lost_teeth': record.early_lost_teeth,
        'occlusion_type': record.occlusion_type,
        'molar_relationship': record.molar_relationship,
        'anterior_overbite': record.anterior_overbite,
        'gingival_bite': record.gingival_bite,
        'anterior_overjet': record.anterior_overjet,
        'anterior_overjet_mm': record.anterior_overjet_mm,
        'anterior_open_bite': record.anterior_open_bite,
        'anterior_open_bite_mm': record.anterior_open_bite_mm,
        'upper_crowding': record.upper_crowding,
        'upper_crowding_mm': record.upper_crowding_mm,
        'lower_crowding': record.lower_crowding,
        'lower_crowding_mm': record.lower_crowding_mm,
        'arch_width': record.arch_width,
        'occlusal_curve': record.occlusal_curve,
        'crossbite': record.crossbite,
        'labial_buccal': record.labial_buccal,
        'lingual_palatal': record.lingual_palatal,
        'infraposition': record.infraposition,
        'supraposition': record.supraposition,
        'mandibular_retrusion': record.mandibular_retrusion,
        'open_bite': record.open_bite,
        'crowding': record.crowding,
        'scissors_bite': record.scissors_bite,
        'rotation': record.rotation,
        'inversion': record.inversion,
        'eversion': record.eversion,
        'supernumerary_teeth': record.supernumerary_teeth,
        'congenital_missing': record.congenital_missing,
        'hypoplasia': record.hypoplasia,
        'upper_midline': record.upper_midline,
        'upper_midline_mm': record.upper_midline_mm,
        'lower_midline': record.lower_midline,
        'lower_midline_mm': record.lower_midline_mm,
        'other_notes': record.other_notes,
        'maxilla': record.maxilla,
        'mandible': record.mandible,
        'upper_alveolar': record.upper_alveolar,
        'lower_alveolar': record.lower_alveolar,
        'facial_symmetry': record.facial_symmetry,
        'facial_symmetry_mm': record.facial_symmetry_mm,
        'middle_third': record.middle_third,
        'lower_third': record.lower_third,
        'nasolabial_fold': record.nasolabial_fold,
        'lip_incompetence': record.lip_incompetence,
        'buccal_fossa': record.buccal_fossa,
        'joint_examination': record.joint_examination,
        # 新增字段
        'dental_calculus': record.dental_calculus,
        'soft_plaque': record.soft_plaque,
        'gingival_color': record.gingival_color,
        'gingival_color_teeth': record.gingival_color_teeth,
        'gingival_shape': record.gingival_shape,
        'gingival_shape_teeth': record.gingival_shape_teeth,
        'gingival_shape_exposure': record.gingival_shape_exposure,
        'gingival_texture': record.gingival_texture,
        'gingival_texture_teeth': record.gingival_texture_teeth,
        'gingival_bleeding': record.gingival_bleeding,
        'gingival_bleeding_teeth': record.gingival_bleeding_teeth,
        'gingival_bleeding_index': record.gingival_bleeding_index,
        'gingival_pus': record.gingival_pus,
        'gingival_pus_teeth': record.gingival_pus_teeth,
        'gingival_pus_nature': record.gingival_pus_nature,
        'tooth_mobility': record.tooth_mobility,
        'dentition_type': record.dentition_type,
        'dentition_completeness': record.dentition_completeness,
        'decayed_teeth': record.decayed_teeth,
        'unerupted_teeth': record.unerupted_teeth,
        'unerupted_reason': record.unerupted_reason,
        'supernumerary_shape': record.supernumerary_shape,
        'missing_teeth': record.missing_teeth,
        'missing_reason': record.missing_reason,
        'upper_arrangement': record.upper_arrangement,
        'lower_arrangement': record.lower_arrangement,
        'upper_spacing': record.upper_spacing,
        'upper_spacing_mm': record.upper_spacing_mm,
        'lower_spacing': record.lower_spacing,
        'lower_spacing_mm': record.lower_spacing_mm,
        'molar_relationship_left': record.molar_relationship_left,
        'molar_relationship_right': record.molar_relationship_right,
        'canine_relationship_left': record.canine_relationship_left,
        'canine_relationship_right': record.canine_relationship_right,
        'occlusal_curve_depth': record.occlusal_curve_depth,
        'anterior_overjet_type': record.anterior_overjet_type,
        'occlusal_curve_depth_arch': record.occlusal_curve_depth_arch,
        'reverse_scissors_bite': record.reverse_scissors_bite,
        'transposition': record.transposition,
        'keratinized_gum': record.keratinized_gum,
        'treatment_goal': record.treatment_goal,
        # JSON格式字段
        'periodontal_condition': json.loads(record.periodontal_condition) if record.periodontal_condition else None,
        'facial_examination': json.loads(record.facial_examination) if record.facial_examination else None,
        'auxiliary_examination': json.loads(record.auxiliary_examination) if record.auxiliary_examination else None,
        'treatment_plan': json.loads(record.treatment_plan) if record.treatment_plan else None,
        'annotator': {'username': record.annotator.username} if record.annotator else None,
        'updated_at': record.updated_at.isoformat() if record.updated_at else None,
        'image_path': record.image_path,
        'images': []
    }
    
    # 添加图片列表
    if record.images:
        for img in record.images:
            record_data['images'].append({
                'id': img.id,
                'image_path': img.image_path,
                'image_order': img.image_order
            })
    
    return jsonify({
        'success': True,
        'record': record_data
    })

