#!/usr/bin/env python3
"""添加ocr_results字段到medical_record表"""
from app import create_app, db
from app.models import MedicalRecord

app = create_app()
with app.app_context():
    try:
        # 检查字段是否已存在
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('medical_record')]
        
        if 'ocr_results' in columns:
            print("✅ ocr_results字段已存在，无需迁移")
        else:
            print("📝 添加ocr_results字段...")
            from sqlalchemy import text
            with db.engine.connect() as conn:
                conn.execute(text("ALTER TABLE medical_record ADD COLUMN ocr_results TEXT"))
                conn.commit()
            print("✅ ocr_results字段添加成功！")
    except Exception as e:
        print(f"❌ 迁移失败: {e}")
        import traceback
        traceback.print_exc()
        db.session.rollback()
