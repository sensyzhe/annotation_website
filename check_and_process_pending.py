#!/usr/bin/env python3
"""
检查并处理pending状态的面部图片
可以定期运行此脚本来处理pending状态的图片
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import OralImage
from app.services.facial_ai_service import auto_process_facial_image

app = create_app()
with app.app_context():
    # 查询所有pending状态的面部图片
    pending_images = OralImage.query.filter(
        OralImage.image_type == 'facial',
        OralImage.ai_processing_status == 'pending'
    ).order_by(OralImage.created_at.asc()).limit(10).all()  # 每次处理10张
    
    if not pending_images:
        print('没有需要处理的图片')
        sys.exit(0)
    
    print(f'找到 {len(pending_images)} 张pending状态的面部图片')
    
    success_count = 0
    fail_count = 0
    
    for img in pending_images:
        print(f'\n处理图片 ID={img.id}, type={img.photo_type}, created={img.created_at}')
        try:
            result = auto_process_facial_image(img.id)
            if result:
                print(f'  ✅ 处理成功')
                success_count += 1
            else:
                print(f'  ❌ 处理失败（返回False）')
                fail_count += 1
        except Exception as e:
            print(f'  ❌ 处理异常: {type(e).__name__}: {str(e)}')
            import traceback
            traceback.print_exc()
            fail_count += 1
    
    print(f'\n处理完成：成功 {success_count} 张，失败 {fail_count} 张')


