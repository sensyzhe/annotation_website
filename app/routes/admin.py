"""管理员相关路由"""
from flask import Blueprint, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import OralImage
from app.services.facial_ai_service import auto_process_facial_image

admin_bp = Blueprint('admin', __name__, url_prefix='')


@admin_bp.route('/admin/process_pending_facial_images', methods=['POST'])
@login_required
def process_pending_facial_images():
    """处理pending状态的面部图片（管理员功能）"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': '仅管理员可访问'}), 403
    
    try:
        # 查询所有pending状态的面部图片
        pending_images = OralImage.query.filter(
            OralImage.image_type == 'facial',
            OralImage.ai_processing_status == 'pending'
        ).limit(10).all()  # 每次最多处理10张
        
        if not pending_images:
            return jsonify({
                'success': True,
                'message': '没有需要处理的图片',
                'processed': 0
            })
        
        success_count = 0
        fail_count = 0
        
        for img in pending_images:
            try:
                result = auto_process_facial_image(img.id)
                if result:
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f'[处理pending图片] 图片 {img.id} 处理失败: {str(e)}')
                fail_count += 1
        
        return jsonify({
            'success': True,
            'message': f'处理完成：成功 {success_count} 张，失败 {fail_count} 张',
            'processed': len(pending_images),
            'success': success_count,
            'failed': fail_count
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'处理失败: {str(e)}'
        }), 500
