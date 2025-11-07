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
    patient_id = db.Column(db.String(100), unique=True, nullable=False)  # 用户输入的病人ID
    uploader_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, in_progress, completed, reviewed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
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
    is_completed = db.Column(db.Boolean, default=False)  # 是否完成标注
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
    id = db.Column(db.Integer, primary_key=True)
    oral_image_id = db.Column(db.Integer, db.ForeignKey('oral_image.id'), nullable=False)
    lesion_type = db.Column(db.String(50), nullable=False)  # 病灶类型
    color = db.Column(db.String(20), nullable=False)  # 标注颜色
    points = db.Column(db.Text, nullable=False)  # 点序列JSON: [{"x": 0.1, "y": 0.2}, ...]
    notes = db.Column(db.Text)  # 备注
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
