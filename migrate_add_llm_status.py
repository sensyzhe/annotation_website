"""
数据库迁移脚本：添加llm_processing_status和llm_processing_log字段
运行方式：python migrate_add_llm_status.py
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import MedicalRecord

def migrate():
    """添加llm_processing_status和llm_processing_log字段"""
    app = create_app()
    
    with app.app_context():
        print("开始迁移：添加llm_processing_status和llm_processing_log字段...")
        
        # SQLite不支持直接ALTER TABLE ADD COLUMN，需要检查字段是否存在
        from sqlalchemy import inspect, text
        
        inspector = inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('medical_record')]
        
        added_fields = []
        
        if 'llm_processing_status' not in columns:
            try:
                with db.engine.connect() as conn:
                    conn.execute(text("ALTER TABLE medical_record ADD COLUMN llm_processing_status VARCHAR(50)"))
                    conn.commit()
                print("✅ 成功添加llm_processing_status字段")
                added_fields.append('llm_processing_status')
            except Exception as e:
                print(f"⚠️ 添加llm_processing_status字段失败: {e}")
        else:
            print("✅ llm_processing_status字段已存在，跳过")
        
        if 'llm_processing_log' not in columns:
            try:
                with db.engine.connect() as conn:
                    conn.execute(text("ALTER TABLE medical_record ADD COLUMN llm_processing_log TEXT"))
                    conn.commit()
                print("✅ 成功添加llm_processing_log字段")
                added_fields.append('llm_processing_log')
            except Exception as e:
                print(f"⚠️ 添加llm_processing_log字段失败: {e}")
        else:
            print("✅ llm_processing_log字段已存在，跳过")
        
        if added_fields:
            print(f"✅ 迁移完成，已添加 {len(added_fields)} 个字段")
        else:
            print("✅ 所有字段已存在，无需迁移")

if __name__ == '__main__':
    migrate()

