#!/usr/bin/env python3
"""
数据库迁移脚本：为MedicalRecord表添加新字段
根据新的病历模板添加所有必需字段
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from sqlalchemy import text

def migrate():
    app = create_app()
    with app.app_context():
        try:
            # 新字段列表
            new_columns = [
                # 一、基本信息
                ("hospital_name", "VARCHAR(200)"),
                ("internal_record_id", "VARCHAR(100)"),
                ("doctor_name", "VARCHAR(100)"),
                ("patient_name", "VARCHAR(100)"),
                ("gender", "VARCHAR(10)"),
                ("age", "VARCHAR(50)"),
                ("birth_date", "VARCHAR(50)"),
                ("ethnicity", "VARCHAR(50)"),
                ("occupation", "VARCHAR(100)"),
                ("phone", "VARCHAR(50)"),
                ("address", "TEXT"),
                ("visit_date", "VARCHAR(50)"),
                # 二、主诉
                ("chief_complaint", "TEXT"),
                ("disease_duration", "VARCHAR(100)"),
                # 三、现病史
                ("present_illness", "TEXT"),
                # 四、既往史
                ("past_history", "TEXT"),
                # 五、家族史
                ("family_history", "TEXT"),
                # 六、临床检查 - 口腔内
                ("periodontal_condition", "TEXT"),
                ("dentition_type", "VARCHAR(50)"),
                ("dentition_completeness", "TEXT"),
                ("decayed_teeth", "TEXT"),
                ("upper_spacing", "VARCHAR(50)"),
                ("upper_spacing_mm", "VARCHAR(50)"),
                ("lower_spacing", "VARCHAR(50)"),
                ("lower_spacing_mm", "VARCHAR(50)"),
                ("molar_relationship_left", "VARCHAR(100)"),
                ("molar_relationship_right", "VARCHAR(100)"),
                ("canine_relationship_left", "VARCHAR(50)"),
                ("canine_relationship_right", "VARCHAR(50)"),
                ("occlusal_curve_depth", "VARCHAR(50)"),
                # 六、临床检查 - 口腔外
                ("facial_examination", "TEXT"),
                # 七、辅助检查
                ("auxiliary_examination", "TEXT"),
                # 八、诊断
                ("primary_diagnosis", "TEXT"),
                ("secondary_diagnosis", "TEXT"),
                # 九、治疗计划
                ("treatment_goal", "TEXT"),
                ("treatment_plan", "TEXT"),
                # 其他
                ("keratinized_gum", "VARCHAR(50)"),
            ]
            
            with db.engine.connect() as conn:
                # 检查表是否存在
                result = conn.execute(text("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name='medical_record'
                """))
                if not result.fetchone():
                    print("❌ medical_record表不存在")
                    return False
                
                # 检查每个字段是否存在，不存在则添加
                for col_name, col_type in new_columns:
                    try:
                        # SQLite 检查列是否存在的方法
                        result = conn.execute(text(f"""
                            PRAGMA table_info(medical_record)
                        """))
                        columns = [row[1] for row in result.fetchall()]
                        
                        if col_name not in columns:
                            print(f"添加字段: {col_name}")
                            conn.execute(text(f"""
                                ALTER TABLE medical_record 
                                ADD COLUMN {col_name} {col_type}
                            """))
                            conn.commit()
                            print(f"✅ 成功添加字段: {col_name}")
                        else:
                            print(f"⏭️  字段已存在: {col_name}")
                    except Exception as e:
                        print(f"❌ 添加字段 {col_name} 时出错: {str(e)}")
                        # 继续处理其他字段
                        continue
                
                print("\n✅ 迁移完成！")
                return True
                
        except Exception as e:
            print(f"❌ 迁移失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == '__main__':
    print("开始数据库迁移...")
    if migrate():
        print("✅ 迁移成功完成")
        sys.exit(0)
    else:
        print("❌ 迁移失败")
        sys.exit(1)


