from app import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='user')  # user, admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == 'admin'

class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(100))  # 保留字段但不再使用，用于兼容旧数据（可空）
    uploader_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, in_progress, completed, reviewed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 基本信息（仅上传者可见）
    hospital_name = db.Column(db.String(200))  # 医院名称
    internal_record_id = db.Column(db.String(100), unique=True, nullable=False)  # 院内病历号（唯一标识）
    doctor_name = db.Column(db.String(100))  # 医生姓名
    patient_name = db.Column(db.String(100))  # 患者姓名
    gender = db.Column(db.String(10))  # 性别：男/女
    age = db.Column(db.String(50))  # 年龄
    birth_date = db.Column(db.String(50))  # 出生日期
    ethnicity = db.Column(db.String(50))  # 民族
    occupation = db.Column(db.String(100))  # 职业
    phone = db.Column(db.String(50))  # 联系电话
    address = db.Column(db.Text)  # 家庭住址
    visit_date = db.Column(db.String(50))  # 就诊日期
    
    # 关系
    uploader = db.relationship('User', backref='patients')
    medical_record = db.relationship('MedicalRecord', backref='patient', uselist=False, cascade='all, delete-orphan')
    oral_images = db.relationship('OralImage', backref='patient', lazy=True, cascade='all, delete-orphan')

class MedicalRecordImage(db.Model):
    """病历图片表 - 支持一个病历有多张图片"""
    id = db.Column(db.Integer, primary_key=True)
    medical_record_id = db.Column(db.Integer, db.ForeignKey('medical_record.id', ondelete='CASCADE'), nullable=False)
    image_path = db.Column(db.String(255), nullable=False)
    image_order = db.Column(db.Integer, default=0)  # 图片顺序
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    medical_record = db.relationship('MedicalRecord', backref=db.backref('images', lazy=True, cascade='all, delete-orphan'))

class MedicalRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    annotator_id = db.Column(db.Integer, db.ForeignKey('user.id'))  # 标注者
    image_path = db.Column(db.String(255), nullable=False)  # 保留作为主图片（第一张）用于兼容
    is_completed = db.Column(db.Boolean, default=False)  # 是否完成标注
    # 审核字段
    review_status = db.Column(db.String(20), default=None)  # None(未完成), pending(待审核), approved(已通过), rejected(已驳回)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)
    review_notes = db.Column(db.Text)
    
    # 正畸病历字段
    # 1. 口腔一般情况
    oral_hygiene = db.Column(db.String(50))  # 口腔卫生：好/中/差
    periodontal = db.Column(db.Text)  # 牙周
    dental_caries = db.Column(db.Text)  # 龋齿
    retained_deciduous_teeth = db.Column(db.Text)  # 滞留乳牙
    early_lost_teeth = db.Column(db.Text)  # 早失牙
    
    # 2. 𬌗类型
    occlusion_type = db.Column(db.String(50))  # 乳/替/恒
    
    # 3. 磨牙关系
    molar_relationship = db.Column(db.Text)  # 1-8的选项
    
    # 4. 前牙覆𬌗
    anterior_overbite = db.Column(db.String(50))  # 正常/I°/II°/III°
    gingival_bite = db.Column(db.String(10))  # +/-
    
    # 5. 前牙覆盖
    anterior_overjet = db.Column(db.String(50))  # 正常/I°/II°/III°
    anterior_overjet_mm = db.Column(db.String(50))  # 测量值(mm)
    
    # 6. 前牙开𬌗
    anterior_open_bite = db.Column(db.String(50))  # I°/II°/III°
    anterior_open_bite_mm = db.Column(db.String(50))  # 测量值(mm)
    
    # 7. 牙列拥挤
    upper_crowding = db.Column(db.String(50))  # I°/II°/III°
    upper_crowding_mm = db.Column(db.String(50))  # 测量值(mm)
    lower_crowding = db.Column(db.String(50))  # I°/II°/III°
    lower_crowding_mm = db.Column(db.String(50))  # 测量值(mm)
    
    # 8. 牙弓特征
    arch_width = db.Column(db.Text)  # 牙弓宽度
    occlusal_curve = db.Column(db.Text)  # 纵𬌗曲线
    
    # 9. 错𬌗牙齿
    crossbite = db.Column(db.Text)  # 反𬌗
    labial_buccal = db.Column(db.Text)  # 唇颊向
    lingual_palatal = db.Column(db.Text)  # 舌腭向
    infraposition = db.Column(db.Text)  # 低位
    supraposition = db.Column(db.Text)  # 高位
    mandibular_retrusion = db.Column(db.String(10))  # 下颌后退：可/否
    open_bite = db.Column(db.Text)  # 开𬌗
    crowding = db.Column(db.Text)  # 拥挤
    scissors_bite = db.Column(db.Text)  # (正、反)锁𬌗
    rotation = db.Column(db.Text)  # 扭转
    inversion = db.Column(db.Text)  # 内翻
    eversion = db.Column(db.Text)  # 外翻
    supernumerary_teeth = db.Column(db.Text)  # 多生牙
    congenital_missing = db.Column(db.Text)  # 先天缺失
    hypoplasia = db.Column(db.Text)  # 发育不良
    
    # 10. 中线
    upper_midline = db.Column(db.String(50))  # 正/左偏/右偏
    upper_midline_mm = db.Column(db.String(50))  # 偏移量(mm)
    lower_midline = db.Column(db.String(50))  # 正/左偏/右偏
    lower_midline_mm = db.Column(db.String(50))  # 偏移量(mm)
    
    # 11. 其他
    other_notes = db.Column(db.Text)
    
    # 12. 颌体
    maxilla = db.Column(db.String(50))  # 上颌：正常/前突/后缩
    mandible = db.Column(db.String(50))  # 下颌：正常/前突/后缩
    
    # 13. 齿槽座
    upper_alveolar = db.Column(db.String(50))  # 上：丰满/欠丰满/凹陷
    lower_alveolar = db.Column(db.String(50))  # 下：丰满/欠丰满/凹陷
    
    # 14. 面部
    facial_symmetry = db.Column(db.String(50))  # 对称/颊左偏/颊右偏
    facial_symmetry_mm = db.Column(db.String(50))  # 偏移量(mm)
    middle_third = db.Column(db.String(50))  # 面中1/3：正常/凹陷/过突
    lower_third = db.Column(db.String(50))  # 面下1/3：正常/过短/过长
    nasolabial_fold = db.Column(db.String(50))  # 颊唇沟：无/明显
    lip_incompetence = db.Column(db.String(50))  # 开唇露齿：轻/中/重
    buccal_fossa = db.Column(db.String(50))  # 颊窝：无/明显
    joint_examination = db.Column(db.Text)  # 关节检查
    
    # OCR识别结果（JSON格式，存储所有图片的OCR文本）
    ocr_results = db.Column(db.Text)  # JSON字符串：存储OCR识别结果
    
    # 大模型自动填充结果（JSON格式，存储自动填充的结构化数据）
    auto_filled_data = db.Column(db.Text)  # JSON字符串：存储大模型自动填充的数据
    
    # 大模型处理状态（用于跟踪处理进度）
    llm_processing_status = db.Column(db.String(50))  # processing, completed, failed, not_started
    llm_processing_log = db.Column(db.Text)  # 存储处理过程的日志信息
    
    # ========== 新增字段：根据新模板重构 ==========
    # 一、基本信息
    hospital_name = db.Column(db.String(200))  # 医院名称
    internal_record_id = db.Column(db.String(100))  # 院内病历号
    doctor_name = db.Column(db.String(100))  # 医生姓名
    patient_name = db.Column(db.String(100))  # 姓名
    gender = db.Column(db.String(10))  # 性别：男/女
    age = db.Column(db.String(50))  # 年龄
    birth_date = db.Column(db.String(50))  # 出生日期
    ethnicity = db.Column(db.String(50))  # 民族
    occupation = db.Column(db.String(100))  # 职业
    phone = db.Column(db.String(50))  # 联系电话
    address = db.Column(db.Text)  # 家庭住址
    visit_date = db.Column(db.String(50))  # 就诊日期
    
    # 二、主诉
    chief_complaint = db.Column(db.Text)  # 主诉内容
    disease_duration = db.Column(db.String(100))  # 病程（年/月）
    
    # 三、现病史（JSON格式存储详细内容）
    present_illness = db.Column(db.Text)  # JSON格式：存储现病史的详细内容
    
    # 四、既往史（JSON格式存储详细内容）
    past_history = db.Column(db.Text)  # JSON格式：存储全身病史、口腔既往史、不良习惯史
    
    # 五、家族史
    family_history = db.Column(db.Text)  # JSON格式：存储家族史
    
    # 六、临床检查 - 口腔内检查
    # 牙周情况（JSON格式）
    periodontal_condition = db.Column(db.Text)  # JSON格式：存储牙周详细检查
    
    # 牙周情况详细字段（与 medical_record.html 中的表单字段名一致）
    dental_calculus = db.Column(db.String(50))  # 牙石：+/++/+++
    soft_plaque = db.Column(db.String(50))  # 软垢：少量/中量/大量
    gingival_color = db.Column(db.String(50))  # 牙龈颜色：正常（粉红色）/暗红/鲜红/苍白
    gingival_color_teeth = db.Column(db.String(100))  # 异常牙位
    gingival_shape = db.Column(db.String(50))  # 牙龈形态：正常/肿胀/增生/萎缩
    gingival_shape_teeth = db.Column(db.String(100))  # 萎缩牙位
    gingival_shape_exposure = db.Column(db.String(50))  # 根面暴露mm
    gingival_texture = db.Column(db.String(50))  # 牙龈质地：坚韧/松软/脆弱
    gingival_texture_teeth = db.Column(db.String(100))  # 异常牙位
    gingival_bleeding = db.Column(db.String(50))  # 出血情况：无出血/点状出血/片状出血
    gingival_bleeding_teeth = db.Column(db.String(100))  # 出血牙位
    gingival_bleeding_index = db.Column(db.String(50))  # BI/SBI指数
    gingival_pus = db.Column(db.String(10))  # 溢脓：有/无
    gingival_pus_teeth = db.Column(db.String(100))  # 溢脓牙位
    gingival_pus_nature = db.Column(db.String(50))  # 脓液性质：稀薄/黏稠
    tooth_mobility = db.Column(db.String(100))  # 牙齿松动：牙位+（I/II/III°）
    
    # 牙列情况（部分已有字段，新增补充）
    dentition_type = db.Column(db.String(50))  # 牙列类型：恒牙列/混合牙列/乳牙列
    dentition_completeness = db.Column(db.Text)  # 牙列完整性描述
    decayed_teeth = db.Column(db.Text)  # 龋坏牙位
    # 完整性详细字段
    unerupted_teeth = db.Column(db.String(100))  # 未萌牙位
    unerupted_reason = db.Column(db.String(200))  # 萌出受阻原因
    supernumerary_shape = db.Column(db.String(100))  # 多生牙形态
    missing_teeth = db.Column(db.String(100))  # 缺失牙位
    missing_reason = db.Column(db.String(200))  # 缺失原因
    
    # 牙齿排列（已有upper_crowding, lower_crowding，补充）
    upper_arrangement = db.Column(db.String(50))  # 上颌排列：整齐/拥挤/间隙
    lower_arrangement = db.Column(db.String(50))  # 下颌排列：整齐/拥挤/间隙
    upper_spacing = db.Column(db.String(50))  # 上颌间隙
    upper_spacing_mm = db.Column(db.String(50))  # 上颌间隙总量(mm)
    lower_spacing = db.Column(db.String(50))  # 下颌间隙
    lower_spacing_mm = db.Column(db.String(50))  # 下颌间隙总量(mm)
    
    # 咬合关系（部分已有，新增补充）
    # 磨牙关系（已有molar_relationship，可能需要细化）
    molar_relationship_left = db.Column(db.String(100))  # 左侧磨牙关系
    molar_relationship_right = db.Column(db.String(100))  # 右侧磨牙关系
    canine_relationship_left = db.Column(db.String(50))  # 左侧尖牙关系：近中/中性/远中
    canine_relationship_right = db.Column(db.String(50))  # 右侧尖牙关系：近中/中性/远中
    occlusal_curve_depth = db.Column(db.String(50))  # 纵HE曲线深度(mm)
    occlusal_curve_depth_arch = db.Column(db.String(50))  # 纵𬌗曲线（牙弓特征）
    
    # 前牙覆盖（已有anterior_overjet，补充）
    anterior_overjet_type = db.Column(db.String(50))  # 前牙覆盖类型：反颌/深覆盖
    # 牙弓宽度（已有arch_width，补充）
    upper_arch_width = db.Column(db.String(50))  # 上牙弓宽度：正常/宽/窄
    lower_arch_width = db.Column(db.String(50))  # 下牙弓宽度：正常/宽/窄
    
    # 错𬌗牙齿（已有部分字段，补充）
    reverse_scissors_bite = db.Column(db.String(100))  # 反锁𬌗牙位
    transposition = db.Column(db.String(100))  # 易位或异位牙位
    
    # 六、临床检查 - 口腔外检查（JSON格式存储详细内容）
    facial_examination = db.Column(db.Text)  # JSON格式：存储面部形态、唇齿关系等
    # 关节检查（已有joint_examination字段）
    
    # 七、辅助检查
    auxiliary_examination = db.Column(db.Text)  # JSON格式：存储X线检查、CBCT等
    
    # 八、诊断
    primary_diagnosis = db.Column(db.Text)  # 主要诊断
    secondary_diagnosis = db.Column(db.Text)  # 次要诊断
    
    # 九、治疗计划
    treatment_goal = db.Column(db.Text)  # 治疗目标/原则
    treatment_plan = db.Column(db.Text)  # JSON格式：存储治疗方案详情
    
    # 其他补充字段
    keratinized_gum = db.Column(db.String(50))  # 角化龈：薄龈型/厚龈型
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系定义
    annotator = db.relationship('User', backref='annotated_medical_records', foreign_keys=[annotator_id])
    reviewer = db.relationship('User', backref='reviewed_medical_records', foreign_keys=[reviewer_id])

class OralImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    annotator_id = db.Column(db.Integer, db.ForeignKey('user.id'))  # 标注者
    image_path = db.Column(db.String(255), nullable=False)
    image_type = db.Column(db.String(20), default='intraoral')  # 图片类型：facial(面部图片), intraoral(口腔内图片)
    photo_type = db.Column(db.String(50))  # 面部图片子类型：frontal(正面照), lateral(侧面照), smile(微笑照)；口腔内为null
    is_completed = db.Column(db.Boolean, default=False)  # 是否完成标注
    ai_processing_status = db.Column(db.String(20), default='pending')  # AI识别状态：pending(待处理), processing(处理中), completed(已完成), failed(失败)
    # 审核字段
    review_status = db.Column(db.String(20), default=None)  # None(未完成), pending(待审核), approved(已通过), rejected(已驳回)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)
    review_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    annotations = db.relationship('Annotation', backref='oral_image', lazy=True, cascade='all, delete-orphan')
    
    # 关系定义
    annotator = db.relationship('User', backref='annotated_oral_images', foreign_keys=[annotator_id])
    reviewer = db.relationship('User', backref='reviewed_oral_images', foreign_keys=[reviewer_id])

class Annotation(db.Model):
    """口腔图片标注模型 - 支持详细的正畸标注"""
    id = db.Column(db.Integer, primary_key=True)
    oral_image_id = db.Column(db.Integer, db.ForeignKey('oral_image.id'), nullable=False)
    
    # 标注基本信息
    annotation_type = db.Column(db.String(50), nullable=False)  # 标注类型：tooth_position(牙位), tooth_disease(牙体疾病), periodontal(牙周疾病), restoration(修复体), developmental(发育异常), dentition(牙列异常)
    
    # 牙位标注（适用于所有类型）
    tooth_position = db.Column(db.String(20))  # 牙位：如"11", "21", "A1", "多生牙", "融合牙"
    
    # 几何数据
    points = db.Column(db.Text)  # 点序列JSON: [{"x": 0.1, "y": 0.2}, ...] - 用于边界、病变部位勾画
    color = db.Column(db.String(20))  # 标注颜色（用于显示）
    
    # 标注详细属性（JSON格式存储，根据annotation_type不同存储不同结构）
    # 结构示例见下方注释
    attributes = db.Column(db.Text)  # JSON格式存储详细属性
    
    # 备注
    notes = db.Column(db.Text)  # 额外备注
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class FacialAnnotation(db.Model):
    """面部图片标注模型 - 用于面部特征点标注（统一标注所有面部图片）"""
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)  # 关联到患者，而不是单张图片
    
    # 标注数据（JSON格式，按照片类型组织）
    # 结构: {
    #   "frontal": {"annotation_data": {...}, "landmark_points": [...], "measurements": {...}},
    #   "lateral": {"annotation_data": {...}, "landmark_points": [...], "measurements": {...}},
    #   "smile": {"annotation_data": {...}, "landmark_points": [...], "measurements": {...}}
    # }
    annotations_by_type = db.Column(db.Text)  # JSON格式存储所有照片类型的标注数据
    
    # 标注者信息
    annotator_id = db.Column(db.Integer, db.ForeignKey('user.id'))  # 标注者
    is_completed = db.Column(db.Boolean, default=False)  # 是否完成标注
    
    # 备注
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系（设置级联删除）
    patient = db.relationship('Patient', backref=db.backref('facial_annotations', lazy=True, cascade='all, delete-orphan'))
    annotator = db.relationship('User', backref='annotated_facial_annotations', foreign_keys=[annotator_id])

"""
FacialAnnotation.annotation_data JSON结构说明：

1. frontal (正面照):
{
    "symmetry": {
        "status": "对称/不对称",
        "asymmetric_parts": ["额部", "眼部", ...],  # 不对称部位
        "difference_mm": "2"  # 不对称差异程度
    },
    "lip_static": {
        "lip_shape": "正常/厚唇/薄唇/唇短缩",
        "closure": "闭合/唇闭合不全",
        "coverage": "覆盖牙冠1/3/覆盖过多/覆盖不足",
        "exposure_mm": "2"  # 暴露牙冠长度
    },
    "chin": {
        "labiomental_groove": "深/不明显/平坦",
        "tension": "闭嘴紧张",
        "tension_degree": "轻度/中度/重度",
        "mental_fossa": "无/浅/深",
        "fossa_depth": "轻度/中度/重度"
    }
}

2. lateral (侧面照):
{
    "profile_type": "直面型/凸面型/凹面型",
    "dominant_factor": "上颌前突/下颌后缩/双颌前突/下颌前突",
    "vertical_type": "低角/均角/高角",
    "middle_third": {
        "status": "协调/凹陷/前突/过长/过短"
    },
    "lower_third": {
        "status": "协调/过短/过长"
    }
}

3. smile (微笑照):
{
    "occlusal_plane": {
        "status": "正常/偏斜",
        "cant_direction": "左侧高/右侧高"
    },
    "lip_dynamic": {
        "exposure_status": "露齿正常/露齿过少/露齿过多"
    },
    "gingival_smile": {
        "has_exposure": true,
        "degree": "轻度/中度/重度",  # ≤1mm/1-2mm/>2mm
        "exposure_mm": "2"
    },
    "smile_line": {
        "type": "低笑线/中笑线/高笑线",
        "symmetry": "对称/不对称",
        "cant_direction": "左侧高/右侧高"
    },
    "midline": {
        "upper": {
            "aligned": false,
            "deviation_direction": "左/右",
            "deviation_mm": "1"
        },
        "lower": {
            "aligned": false,
            "deviation_direction": "左/右",
            "deviation_mm": "1"
        },
        "coordination": {
            "aligned": false,
            "offset_mm": "2",
            "offset_direction": "上中线偏左/上中线偏右"
        }
    }
}
"""

"""
Annotation.attributes JSON结构说明：

1. tooth_position (牙位标注):
{
    "dentition_type": "permanent/mixed/deciduous",  # 恒牙列/混合牙列/乳牙列
    "tooth_number": "11",  # 牙位编号
    "eruption_status": "未萌出/萌出中/完全萌出",
    "impaction": {  # 阻生情况（恒牙）
        "has_impaction": true,
        "position": "水平阻生/近中阻生/远中阻生",
        "degree": "轻度/中度/重度"
    },
    "shedding": {  # 脱落情况（乳牙）
        "status": "未脱落/部分脱落/完全脱落"
    }
}

2. tooth_disease (牙体疾病):
{
    "disease_type": "caries/defect/tetracycline/fluorosis/demineralization/crack/wear",  # 龋齿/牙体缺损/四环素牙/氟斑牙/牙面脱矿/釉质裂纹/磨损
    "caries": {  # 龋齿
        "degree": "浅龋/中龋/深龋"
    },
    "defect": {  # 牙体缺损
        "range": "小范围/中范围/大范围",
        "reason": "外伤/龋坏/磨损/酸蚀/发育异常"
    },
    "tetracycline": {  # 四环素牙
        "color_degree": "轻度/中度/重度",
        "color_range": "局部/全部"
    },
    "fluorosis": {  # 氟斑牙
        "type": "白垩型/着色型/缺损型",
        "range": "单个牙/多个牙/全口牙"
    },
    "wear": {  # 磨损
        "degree": "轻度/中度/重度"
    }
}

3. periodontal (牙周疾病):
{
    "disease_type": "gingivitis/recession",  # 牙龈炎症/牙龈退缩
    "gingivitis": {  # 牙龈炎症
        "degree": "轻度/中度/重度",
        "color": "正常色/淡红色→鲜红色/鲜红色→暗红色/暗红色→紫红色/瘀斑或苍白",
        "shape": "正常形态/龈乳头轻度水肿/龈乳头明显肿胀/牙龈整体肿胀"
    },
    "recession": {  # 牙龈退缩
        "location": "唇颊侧/舌腭侧",
        "degree": "轻度/中度/重度",
        "root_exposure": "部分暴露/完全暴露"
    }
}

4. restoration (修复体):
{
    "type": "filling/inlay/crown/veneer/bridge/implant",  # 充填体/嵌体/全冠/贴面/固定桥/种植体
    "material": "树脂/瓷/金属/玻璃离子/水门汀/烤瓷/全瓷",
    "subtype": ""  # 具体类型，如"种植体基台"、"种植体上部修复体"
}

5. developmental (发育异常):
{
    "anomaly_type": "number/morphology/eruption",  # 数目异常/形态异常/萌出异常
    "number": {  # 数目异常
        "type": "多生牙/缺牙"
    },
    "morphology": {  # 形态异常
        "type": "畸形中央尖/牙中牙/融合牙/双生牙/过小牙/过大牙"
    },
    "eruption": {  # 萌出异常
        "type": "萌出过早/萌出过迟/异位萌出",
        "ectopic_direction": "唇向/舌向/颊向/腭向"  # 异位方向
    }
}

6. dentition (牙列异常):
{
    "anomaly_type": "crowding/spacing/anterior_crossbite/deep_overjet/deep_overbite/posterior_crossbite/scissor_bite",
    # 牙列拥挤/牙列间隙/前牙反合/前牙深覆盖/前牙深覆合/后牙反合/后牙锁合
    "crowding": {  # 牙列拥挤
        "degree": "轻度/中度/重度",
        "space_discrepancy_mm": "4"  # 牙弓间隙差(mm)
    },
    "spacing": {  # 牙列间隙
        "degree": "轻度/中度/重度",
        "total_space_mm": "5"  # 间隙总量(mm)
    },
    "anterior_crossbite": {  # 前牙反合
        "degree": "轻度/中度/重度",
        "coverage_mm": "2"  # 下前牙覆盖上前牙(mm)
    },
    "deep_overjet": {  # 前牙深覆盖
        "degree": "轻度/中度/重度",
        "overjet_mm": "4"  # 覆盖(mm)
    },
    "deep_overbite": {  # 前牙深覆合
        "degree": "轻度/中度/重度"
    }
}
"""


class BugReport(db.Model):
    """Bug反馈表"""
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)  # 反馈者
    title = db.Column(db.String(200), nullable=False)  # 标题
    description = db.Column(db.Text, nullable=False)  # 详细描述
    page_url = db.Column(db.String(500))  # 页面URL（精准定位）
    screenshot_path = db.Column(db.String(500))  # 截图路径（可选）
    status = db.Column(db.String(20), default='pending')  # pending(待处理), processing(处理中), resolved(已解决), closed(已关闭)
    admin_notes = db.Column(db.Text)  # 管理员备注
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    reporter = db.relationship('User', backref='bug_reports')

class TestSample(db.Model):
    """测试样例模型 - 用于保存和重用未标注的病人数据"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)  # 测试样例名称
    description = db.Column(db.Text)  # 描述信息
    
    # 原始病人信息（JSON格式存储）
    patient_data = db.Column(db.Text)  # JSON格式：存储病人的基本信息
    
    # 图片文件路径（JSON格式存储）
    # 格式：{
    #   "medical_records": ["path1", "path2"],
    #   "facial_frontal": ["path1"],
    #   "facial_lateral": ["path1"],
    #   "facial_smile": ["path1"],
    #   "intraoral": ["path1", "path2"]
    # }
    image_paths = db.Column(db.Text)  # JSON格式：存储所有图片的相对路径
    
    # 创建信息
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 关系
    created_by = db.relationship('User', backref='test_samples')
