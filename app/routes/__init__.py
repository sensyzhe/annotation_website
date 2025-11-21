"""路由模块初始化"""
# 导入旧的路由文件（保持向后兼容，逐步迁移）
from app.routes.routes import main

# 导入新的路由模块
from app.routes import auth, annotation, review, patient, medical_record, admin

# 将新路由注册到主蓝图（新路由会覆盖旧的路由）
main.register_blueprint(auth.auth_bp, url_prefix='')
main.register_blueprint(annotation.annotation_bp, url_prefix='')
main.register_blueprint(review.review_bp, url_prefix='')
main.register_blueprint(patient.patient_bp, url_prefix='')
main.register_blueprint(medical_record.medical_record_bp, url_prefix='')
main.register_blueprint(admin.admin_bp, url_prefix='/admin')

# 导出主蓝图
__all__ = ['main']
