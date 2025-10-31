"""
数据库迁移脚本：添加medical_record_image表
"""
import os
import sys
from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import MedicalRecord, MedicalRecordImage

def migrate():
    app = create_app()
    with app.app_context():
        print("开始创建medical_record_image表...")
        
        try:
            conn = db.engine.raw_connection()
            cursor = conn.cursor()
            
            # 检查表是否已存在
            cursor.execute('''
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='medical_record_image'
            ''')
            if cursor.fetchone():
                print("medical_record_image表已存在，跳过创建")
            else:
                # 创建medical_record_image表
                cursor.execute('''
                    CREATE TABLE medical_record_image (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        medical_record_id INTEGER NOT NULL,
                        image_path VARCHAR(255) NOT NULL,
                        image_order INTEGER DEFAULT 0,
                        created_at DATETIME,
                        FOREIGN KEY (medical_record_id) REFERENCES medical_record(id)
                    )
                ''')
                
                # 将现有的image_path迁移到medical_record_image表
                cursor.execute('SELECT id, image_path FROM medical_record WHERE image_path IS NOT NULL')
                records = cursor.fetchall()
                
                print(f"发现 {len(records)} 条病历记录，开始迁移图片...")
                for record_id, image_path in records:
                    cursor.execute('''
                        INSERT INTO medical_record_image (medical_record_id, image_path, image_order, created_at)
                        VALUES (?, ?, 0, datetime('now'))
                    ''', (record_id, image_path))
                
                conn.commit()
                print("✓ medical_record_image表创建成功")
                print(f"✓ 已迁移 {len(records)} 条图片记录")
            
            cursor.close()
            conn.close()
            
            print("\n迁移完成！")
            
        except Exception as e:
            print(f"\n✗ 迁移失败: {str(e)}")
            db.session.rollback()
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    migrate()

