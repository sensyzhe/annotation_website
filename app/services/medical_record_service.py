"""病历相关业务逻辑服务"""
from app import db
from app.models import MedicalRecord
from flask_login import current_user


def save_medical_record_data(medical_record, data, annotator_id):
    """保存病历数据（更新所有字段）"""
    # 检查权限
    if medical_record.annotator_id and medical_record.annotator_id != annotator_id:
        return False, '只有标注者可以保存'
    
    # 首次保存时分配标注者
    if not medical_record.annotator_id:
        medical_record.annotator_id = annotator_id
        medical_record.patient.status = 'in_progress'
    
    # 更新所有字段（从routes.py中复制的完整字段列表）
    # 一、基本信息
    if 'hospital_name' in data:
        medical_record.hospital_name = data.get('hospital_name')
    if 'internal_record_id' in data:
        medical_record.internal_record_id = data.get('internal_record_id')
    if 'doctor_name' in data:
        medical_record.doctor_name = data.get('doctor_name')
    if 'patient_name' in data:
        medical_record.patient_name = data.get('patient_name')
    if 'gender' in data:
        medical_record.gender = data.get('gender')
    if 'age' in data:
        medical_record.age = data.get('age')
    if 'birth_date' in data:
        medical_record.birth_date = data.get('birth_date')
    if 'ethnicity' in data:
        medical_record.ethnicity = data.get('ethnicity')
    if 'occupation' in data:
        medical_record.occupation = data.get('occupation')
    if 'phone' in data:
        medical_record.phone = data.get('phone')
    if 'address' in data:
        medical_record.address = data.get('address')
    if 'visit_date' in data:
        medical_record.visit_date = data.get('visit_date')
    
    # 二、主诉
    if 'chief_complaint' in data:
        medical_record.chief_complaint = data.get('chief_complaint')
    if 'disease_duration' in data:
        medical_record.disease_duration = data.get('disease_duration')
    
    # 三、现病史
    if 'present_illness' in data:
        medical_record.present_illness = data.get('present_illness')
    
    # 四、既往史
    if 'past_history' in data:
        medical_record.past_history = data.get('past_history')
    
    # 五、家族史
    if 'family_history' in data:
        medical_record.family_history = data.get('family_history')
    
    # 六、临床检查 - 口腔内检查
    if 'periodontal_condition' in data:
        medical_record.periodontal_condition = data.get('periodontal_condition')
    if 'dentition_type' in data:
        medical_record.dentition_type = data.get('dentition_type')
    if 'dentition_completeness' in data:
        medical_record.dentition_completeness = data.get('dentition_completeness')
    if 'decayed_teeth' in data:
        medical_record.decayed_teeth = data.get('decayed_teeth')
    if 'upper_spacing' in data:
        medical_record.upper_spacing = data.get('upper_spacing')
    if 'upper_spacing_mm' in data:
        medical_record.upper_spacing_mm = data.get('upper_spacing_mm')
    if 'lower_spacing' in data:
        medical_record.lower_spacing = data.get('lower_spacing')
    if 'lower_spacing_mm' in data:
        medical_record.lower_spacing_mm = data.get('lower_spacing_mm')
    if 'molar_relationship_left' in data:
        medical_record.molar_relationship_left = data.get('molar_relationship_left')
    if 'molar_relationship_right' in data:
        medical_record.molar_relationship_right = data.get('molar_relationship_right')
    if 'canine_relationship_left' in data:
        medical_record.canine_relationship_left = data.get('canine_relationship_left')
    if 'canine_relationship_right' in data:
        medical_record.canine_relationship_right = data.get('canine_relationship_right')
    if 'occlusal_curve_depth' in data:
        medical_record.occlusal_curve_depth = data.get('occlusal_curve_depth')
    if 'keratinized_gum' in data:
        medical_record.keratinized_gum = data.get('keratinized_gum')
    
    # 六、临床检查 - 口腔外检查
    if 'facial_examination' in data:
        medical_record.facial_examination = data.get('facial_examination')
    
    # 七、辅助检查
    if 'auxiliary_examination' in data:
        medical_record.auxiliary_examination = data.get('auxiliary_examination')
    
    # 八、诊断
    if 'primary_diagnosis' in data:
        medical_record.primary_diagnosis = data.get('primary_diagnosis')
    if 'secondary_diagnosis' in data:
        medical_record.secondary_diagnosis = data.get('secondary_diagnosis')
    
    # 九、治疗计划
    if 'treatment_goal' in data:
        medical_record.treatment_goal = data.get('treatment_goal')
    if 'treatment_plan' in data:
        medical_record.treatment_plan = data.get('treatment_plan')
    
    # 原有字段：临床检查 - 口腔内检查
    field_mappings = {
        'oral_hygiene': 'oral_hygiene',
        'periodontal': 'periodontal',
        'dental_caries': 'dental_caries',
        'retained_deciduous_teeth': 'retained_deciduous_teeth',
        'early_lost_teeth': 'early_lost_teeth',
        'occlusion_type': 'occlusion_type',
        'molar_relationship': 'molar_relationship',
        'anterior_overbite': 'anterior_overbite',
        'gingival_bite': 'gingival_bite',
        'anterior_overjet': 'anterior_overjet',
        'anterior_overjet_mm': 'anterior_overjet_mm',
        'anterior_open_bite': 'anterior_open_bite',
        'anterior_open_bite_mm': 'anterior_open_bite_mm',
        'upper_crowding': 'upper_crowding',
        'upper_crowding_mm': 'upper_crowding_mm',
        'lower_crowding': 'lower_crowding',
        'lower_crowding_mm': 'lower_crowding_mm',
        'arch_width': 'arch_width',
        'occlusal_curve': 'occlusal_curve',
        'crossbite': 'crossbite',
        'labial_buccal': 'labial_buccal',
        'lingual_palatal': 'lingual_palatal',
        'infraposition': 'infraposition',
        'supraposition': 'supraposition',
        'mandibular_retrusion': 'mandibular_retrusion',
        'open_bite': 'open_bite',
        'crowding': 'crowding',
        'scissors_bite': 'scissors_bite',
        'rotation': 'rotation',
        'inversion': 'inversion',
        'eversion': 'eversion',
        'supernumerary_teeth': 'supernumerary_teeth',
        'congenital_missing': 'congenital_missing',
        'hypoplasia': 'hypoplasia',
        'upper_midline': 'upper_midline',
        'upper_midline_mm': 'upper_midline_mm',
        'lower_midline': 'lower_midline',
        'lower_midline_mm': 'lower_midline_mm',
        'other_notes': 'other_notes',
        'maxilla': 'maxilla',
        'mandible': 'mandible',
        'upper_alveolar': 'upper_alveolar',
        'lower_alveolar': 'lower_alveolar',
        'facial_symmetry': 'facial_symmetry',
        'facial_symmetry_mm': 'facial_symmetry_mm',
        'middle_third': 'middle_third',
        'lower_third': 'lower_third',
        'nasolabial_fold': 'nasolabial_fold',
        'lip_incompetence': 'lip_incompetence',
        'buccal_fossa': 'buccal_fossa',
        'joint_examination': 'joint_examination',
    }
    
    # 批量更新字段
    for field_name in field_mappings:
        if field_name in data:
            setattr(medical_record, field_name, data.get(field_name))
    
    db.session.commit()
    return True, '保存成功'

