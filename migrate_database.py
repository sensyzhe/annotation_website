#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据库迁移脚本
将旧的数据库结构迁移到新的结构
"""

import os
import shutil
from app import create_app, db
from app.models import User, MedicalRecord, OralImage, Annotation

def migrate():
    app = create_app()
    
    with app.app_context():
        # 备份旧数据库
        if os.path.exists('medical_annotation.db'):
            shutil.copy('medical_annotation.db', 'medical_annotation.db.backup')
            print("✅ 已备份数据库到 medical_annotation.db.backup")
        
        # 删除旧数据库并重建
        try:
            db.drop_all()
            db.create_all()
            print("✅ 数据库结构已更新")
            print("\n新的数据模型：")
            print("- User: 用户表")
            print("- MedicalRecord: 病历表（新增uploader_id, annotator_id, status字段）")
            print("- OralImage: 口腔图片表（新增uploader_id, annotator_id, status字段）")
            print("- Annotation: 标注表")
            print("\n状态说明：")
            print("- pending: 待标注")
            print("- in_progress: 标注中")
            print("- completed: 已完成")
        except Exception as e:
            print(f"❌ 迁移失败: {e}")
            # 恢复备份
            if os.path.exists('medical_annotation.db.backup'):
                shutil.copy('medical_annotation.db.backup', 'medical_annotation.db')
                print("已恢复数据库备份")

if __name__ == '__main__':
    print("⚠️  警告：此操作会重建数据库，清空所有现有数据")
    confirm = input("确认继续？(yes/no): ")
    if confirm.lower() == 'yes':
        migrate()
    else:
        print("已取消")

