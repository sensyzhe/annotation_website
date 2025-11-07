"""
数据库迁移脚本：添加auto_filled_data字段
运行方式：python migrate_add_auto_filled_data.py
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import MedicalRecord

def migrate():
    """添加auto_filled_data字段"""
    app = create_app()
    
    with app.app_context():
        print("开始迁移：添加auto_filled_data字段...")
        
        # SQLite不支持直接ALTER TABLE ADD COLUMN，需要检查字段是否存在
        # 这里使用SQLAlchemy的反射功能检查
        from sqlalchemy import inspect
        
        inspector = inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('medical_record')]
        
        if 'auto_filled_data' in columns:
            print("✅ auto_filled_data字段已存在，跳过迁移")
            return
        
        # 如果不存在，需要手动添加（SQLite需要重建表）
        # 但为了简单，我们使用SQLAlchemy的迁移工具或者直接执行SQL
        try:
            # 对于SQLite，可以使用ALTER TABLE ADD COLUMN（SQLite 3.1.3+支持）
            # SQLAlchemy 2.0使用text()和execute()
            from sqlalchemy import text
            with db.engine.connect() as conn:
                conn.execute(text("ALTER TABLE medical_record ADD COLUMN auto_filled_data TEXT"))
                conn.commit()
            print("✅ 成功添加auto_filled_data字段")
        except Exception as e:
            print(f"⚠️ 添加字段失败: {e}")
            print("提示：如果使用SQLite，可能需要手动添加字段")
            print("或者使用Flask-Migrate进行迁移")
            print("也可以直接使用SQLite命令行工具：")
            print("  sqlite3 medical_annotation.db \"ALTER TABLE medical_record ADD COLUMN auto_filled_data TEXT;\"")

if __name__ == '__main__':
    migrate()

