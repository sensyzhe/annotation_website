#!/usr/bin/env python3
"""
处理pending状态的面部图片AI识别
此脚本可以独立运行，用于批量处理未处理的图片
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import OralImage
from app.services.facial_ai_service import auto_process_facial_image

def process_pending_images(limit=None, verbose=True):
    """
    处理所有pending状态的面部图片

    Args:
        limit: 最多处理多少张图片，None表示处理所有
        verbose: 是否显示详细输出
    """
    app = create_app()
    with app.app_context():
        # 查询pending状态的面部图片，按创建时间排序（先处理老的）
        query = OralImage.query.filter(
            OralImage.image_type == 'facial',
            OralImage.ai_processing_status == 'pending'
        ).order_by(OralImage.created_at.asc())

        if limit:
            query = query.limit(limit)

        pending_images = query.all()

        if not pending_images:
            if verbose:
                print('✅ 没有需要处理的图片')
            return 0, 0

        if verbose:
            print(f'🔄 找到 {len(pending_images)} 张pending状态的面部图片')

        success_count = 0
        fail_count = 0

        for img in pending_images:
            if verbose:
                print(f'  处理图片 ID={img.id:3d}, type={img.photo_type:8s}, created={img.created_at.strftime("%H:%M:%S")}')

            try:
                result = auto_process_facial_image(img.id)
                if result:
                    if verbose:
                        print(f'    ✅ 处理成功')
                    success_count += 1
                else:
                    if verbose:
                        print(f'    ❌ 处理失败（返回False）')
                    fail_count += 1
            except Exception as e:
                if verbose:
                    print(f'    ❌ 处理异常: {type(e).__name__}: {str(e)}')
                fail_count += 1

        if verbose:
            print(f'\n📊 处理完成：成功 {success_count} 张，失败 {fail_count} 张')

        return success_count, fail_count

if __name__ == '__main__':
    # 从命令行参数获取limit
    limit = None
    if len(sys.argv) > 1:
        try:
            limit = int(sys.argv[1])
        except ValueError:
            print(f'无效的limit参数: {sys.argv[1]}')
            sys.exit(1)

    success, fail = process_pending_images(limit=limit, verbose=True)

    # 返回码：0表示成功，1表示有失败
    sys.exit(0 if fail == 0 else 1)
