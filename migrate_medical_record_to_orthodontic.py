#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据库迁移：将MedicalRecord从面部分析字段改为正畸病历字段
警告：此迁移会删除旧的病历标注数据！
"""

import os
import sys

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db

def migrate():
    app = create_app()
    with app.app_context():
        print("开始迁移病历表结构...")
        print("\n警告：此操作将删除所有现有病历标注数据！")
        print("正在执行迁移...")
        
        try:
            # 使用原生SQL修改表结构
            print("\n修改medical_record表结构...")
            
            conn = db.engine.raw_connection()
            cursor = conn.cursor()
            
            # 查询现有病历数量
            cursor.execute('SELECT COUNT(*) FROM medical_record')
            count = cursor.fetchone()[0]
            print(f"发现 {count} 条现有病历标注（旧字段将被删除）")
            
            # SQLite需要重建表
            print("创建新表结构...")
            cursor.execute('''
                CREATE TABLE medical_record_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    patient_id INTEGER NOT NULL,
                    annotator_id INTEGER,
                    image_path VARCHAR(255) NOT NULL,
                    is_completed BOOLEAN DEFAULT 0,
                    review_status VARCHAR(20),
                    reviewer_id INTEGER,
                    reviewed_at DATETIME,
                    review_notes TEXT,
                    
                    -- 1. 口腔一般情况
                    oral_hygiene VARCHAR(50),
                    periodontal TEXT,
                    dental_caries TEXT,
                    retained_deciduous_teeth TEXT,
                    early_lost_teeth TEXT,
                    
                    -- 2. 𬌗类型
                    occlusion_type VARCHAR(50),
                    
                    -- 3. 磨牙关系
                    molar_relationship TEXT,
                    
                    -- 4. 前牙覆𬌗
                    anterior_overbite VARCHAR(50),
                    gingival_bite VARCHAR(10),
                    
                    -- 5. 前牙覆盖
                    anterior_overjet VARCHAR(50),
                    anterior_overjet_mm VARCHAR(50),
                    
                    -- 6. 前牙开𬌗
                    anterior_open_bite VARCHAR(50),
                    anterior_open_bite_mm VARCHAR(50),
                    
                    -- 7. 牙列拥挤
                    upper_crowding VARCHAR(50),
                    upper_crowding_mm VARCHAR(50),
                    lower_crowding VARCHAR(50),
                    lower_crowding_mm VARCHAR(50),
                    
                    -- 8. 牙弓特征
                    arch_width TEXT,
                    occlusal_curve TEXT,
                    
                    -- 9. 错𬌗牙齿
                    crossbite TEXT,
                    labial_buccal TEXT,
                    lingual_palatal TEXT,
                    infraposition TEXT,
                    supraposition TEXT,
                    mandibular_retrusion VARCHAR(10),
                    open_bite TEXT,
                    crowding TEXT,
                    scissors_bite TEXT,
                    rotation TEXT,
                    inversion TEXT,
                    eversion TEXT,
                    supernumerary_teeth TEXT,
                    congenital_missing TEXT,
                    hypoplasia TEXT,
                    
                    -- 10. 中线
                    upper_midline VARCHAR(50),
                    upper_midline_mm VARCHAR(50),
                    lower_midline VARCHAR(50),
                    lower_midline_mm VARCHAR(50),
                    
                    -- 11. 其他
                    other_notes TEXT,
                    
                    -- 12. 颌体
                    maxilla VARCHAR(50),
                    mandible VARCHAR(50),
                    
                    -- 13. 齿槽座
                    upper_alveolar VARCHAR(50),
                    lower_alveolar VARCHAR(50),
                    
                    -- 14. 面部
                    facial_symmetry VARCHAR(50),
                    facial_symmetry_mm VARCHAR(50),
                    middle_third VARCHAR(50),
                    lower_third VARCHAR(50),
                    nasolabial_fold VARCHAR(50),
                    lip_incompetence VARCHAR(50),
                    buccal_fossa VARCHAR(50),
                    joint_examination TEXT,
                    
                    created_at DATETIME,
                    updated_at DATETIME,
                    
                    FOREIGN KEY (patient_id) REFERENCES patient(id),
                    FOREIGN KEY (annotator_id) REFERENCES user(id),
                    FOREIGN KEY (reviewer_id) REFERENCES user(id)
                )
            ''')
            
            # 复制基本数据（保留图片路径和审核状态）
            print("迁移基本数据（图片路径、审核状态等）...")
            cursor.execute('''
                INSERT INTO medical_record_new 
                (id, patient_id, annotator_id, image_path, is_completed, 
                 review_status, reviewer_id, reviewed_at, review_notes, 
                 created_at, updated_at)
                SELECT id, patient_id, annotator_id, image_path, is_completed,
                       review_status, reviewer_id, reviewed_at, review_notes,
                       created_at, updated_at
                FROM medical_record
            ''')
            
            # 删除旧表并重命名新表
            print("替换旧表...")
            cursor.execute('DROP TABLE medical_record')
            cursor.execute('ALTER TABLE medical_record_new RENAME TO medical_record')
            
            # 同时删除orthodontic_record表（如果存在）
            try:
                cursor.execute('DROP TABLE IF EXISTS orthodontic_record')
                print("✓ 已删除orthodontic_record表")
            except:
                pass
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print("✓ 表结构已更新")
            print("\n迁移完成！")
            print("\n新的病历表结构包含以下14个部分：")
            print("1. 口腔一般情况")
            print("2. 𬌗类型")
            print("3. 磨牙关系")
            print("4. 前牙覆𬌗")
            print("5. 前牙覆盖")
            print("6. 前牙开𬌗")
            print("7. 牙列拥挤")
            print("8. 牙弓特征")
            print("9. 错𬌗牙齿")
            print("10. 中线")
            print("11. 其他")
            print("12. 颌体")
            print("13. 齿槽座")
            print("14. 面部")
            print("\n注意：旧的病历标注数据已被清空，请重新标注。")
            
        except Exception as e:
            print(f"\n✗ 迁移失败: {str(e)}")
            db.session.rollback()
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    migrate()


