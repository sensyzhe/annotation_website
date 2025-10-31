#!/usr/bin/env python
"""
迁移脚本：为medical_record_image表添加级联删除约束
"""
import sqlite3
import os
from app import create_app

def migrate():
    app = create_app()
    with app.app_context():
        # 获取数据库URI
        db_uri = app.config.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///medical_annotation.db')
        
        # 处理SQLite URI路径
        if db_uri.startswith('sqlite:///'):
            db_path = db_uri.replace('sqlite:///', '')
            # 如果路径是相对路径，检查instance目录
            if not os.path.isabs(db_path):
                instance_path = os.path.join(os.path.dirname(__file__), 'instance', db_path)
                if os.path.exists(instance_path):
                    db_path = instance_path
                else:
                    db_path = os.path.join(os.path.dirname(__file__), db_path)
        else:
            db_path = db_uri
        
        if not os.path.exists(db_path):
            print(f"数据库文件不存在: {db_path}")
            print(f"尝试查找数据库文件...")
            # 尝试查找
            possible_paths = [
                os.path.join(os.path.dirname(__file__), 'instance', 'medical_annotation.db'),
                os.path.join(os.path.dirname(__file__), 'medical_annotation.db'),
            ]
            for path in possible_paths:
                if os.path.exists(path):
                    db_path = path
                    print(f"找到数据库: {db_path}")
                    break
            else:
                print("无法找到数据库文件")
                return
        
        print(f"开始迁移数据库: {db_path}")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # SQLite不支持直接修改外键约束，需要重建表
            print("检查medical_record_image表...")
            
            # 获取现有数据
            cursor.execute("SELECT id, medical_record_id, image_path, image_order, created_at FROM medical_record_image")
            data = cursor.fetchall()
            print(f"找到 {len(data)} 条记录")
            
            if len(data) > 0:
                # 创建新表（带级联删除）
                print("创建新表结构...")
                cursor.execute("""
                    CREATE TABLE medical_record_image_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        medical_record_id INTEGER NOT NULL,
                        image_path VARCHAR(255) NOT NULL,
                        image_order INTEGER DEFAULT 0,
                        created_at DATETIME,
                        FOREIGN KEY (medical_record_id) REFERENCES medical_record(id) ON DELETE CASCADE
                    )
                """)
                
                # 复制数据
                print("复制数据...")
                cursor.executemany("""
                    INSERT INTO medical_record_image_new 
                    (id, medical_record_id, image_path, image_order, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, data)
                
                # 删除旧表并重命名新表
                print("替换表...")
                cursor.execute("DROP TABLE medical_record_image")
                cursor.execute("ALTER TABLE medical_record_image_new RENAME TO medical_record_image")
                
                # 重建索引（如果需要）
                print("重建索引...")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_medical_record_image_record_id ON medical_record_image(medical_record_id)")
                
                conn.commit()
                print("✅ 迁移完成！")
            else:
                print("表为空，直接删除并重建...")
                cursor.execute("DROP TABLE IF EXISTS medical_record_image")
                cursor.execute("""
                    CREATE TABLE medical_record_image (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        medical_record_id INTEGER NOT NULL,
                        image_path VARCHAR(255) NOT NULL,
                        image_order INTEGER DEFAULT 0,
                        created_at DATETIME,
                        FOREIGN KEY (medical_record_id) REFERENCES medical_record(id) ON DELETE CASCADE
                    )
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_medical_record_image_record_id ON medical_record_image(medical_record_id)")
                conn.commit()
                print("✅ 迁移完成！")
                
        except Exception as e:
            conn.rollback()
            print(f"❌ 迁移失败: {e}")
            import traceback
            traceback.print_exc()
        finally:
            conn.close()

if __name__ == '__main__':
    migrate()

