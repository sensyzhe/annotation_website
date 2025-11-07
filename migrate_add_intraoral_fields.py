"""
数据库迁移脚本：添加口腔内检查的详细字段
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from sqlalchemy import text

app = create_app()

def migrate():
    """添加口腔内检查的详细字段"""
    with app.app_context():
        try:
            # 检查字段是否已存在
            inspector = db.inspect(db.engine)
            existing_columns = [col['name'] for col in inspector.get_columns('medical_record')]
            
            # 需要添加的字段
            fields_to_add = [
                ('dental_calculus', 'VARCHAR(50)'),
                ('soft_plaque', 'VARCHAR(50)'),
                ('gingival_color', 'VARCHAR(50)'),
                ('gingival_color_teeth', 'VARCHAR(100)'),
                ('gingival_shape', 'VARCHAR(50)'),
                ('gingival_shape_teeth', 'VARCHAR(100)'),
                ('gingival_shape_exposure', 'VARCHAR(50)'),
                ('gingival_texture', 'VARCHAR(50)'),
                ('gingival_texture_teeth', 'VARCHAR(100)'),
                ('gingival_bleeding', 'VARCHAR(50)'),
                ('gingival_bleeding_teeth', 'VARCHAR(100)'),
                ('gingival_bleeding_index', 'VARCHAR(50)'),
                ('gingival_pus', 'VARCHAR(10)'),
                ('gingival_pus_teeth', 'VARCHAR(100)'),
                ('gingival_pus_nature', 'VARCHAR(50)'),
                ('tooth_mobility', 'VARCHAR(100)'),
                ('unerupted_teeth', 'VARCHAR(100)'),
                ('unerupted_reason', 'VARCHAR(200)'),
                ('supernumerary_shape', 'VARCHAR(100)'),
                ('missing_teeth', 'VARCHAR(100)'),
                ('missing_reason', 'VARCHAR(200)'),
                ('upper_arrangement', 'VARCHAR(50)'),
                ('lower_arrangement', 'VARCHAR(50)'),
                ('anterior_overjet_type', 'VARCHAR(50)'),
                ('upper_arch_width', 'VARCHAR(50)'),
                ('lower_arch_width', 'VARCHAR(50)'),
                ('occlusal_curve_depth_arch', 'VARCHAR(50)'),
                ('reverse_scissors_bite', 'VARCHAR(100)'),
                ('transposition', 'VARCHAR(100)'),
            ]
            
            added_count = 0
            skipped_count = 0
            
            with db.engine.connect() as conn:
                for field_name, field_type in fields_to_add:
                    if field_name in existing_columns:
                        print(f"⏭️  字段 {field_name} 已存在，跳过")
                        skipped_count += 1
                        continue
                    
                    try:
                        # 添加字段
                        alter_sql = f"ALTER TABLE medical_record ADD COLUMN {field_name} {field_type}"
                        conn.execute(text(alter_sql))
                        conn.commit()
                        print(f"✅ 已添加字段: {field_name}")
                        added_count += 1
                    except Exception as e:
                        print(f"❌ 添加字段 {field_name} 失败: {e}")
                        conn.rollback()
            
            print(f"\n✅ 迁移完成！")
            print(f"   新增字段: {added_count} 个")
            print(f"   跳过字段: {skipped_count} 个")
            
        except Exception as e:
            print(f"❌ 迁移失败: {e}")
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    migrate()

