"""
面部图片AI自动识别服务
在图片上传后自动进行AI识别并保存为默认标注
"""
import os
import json
from flask import current_app
from app import db
from app.models import OralImage, FacialAnnotation

# 尝试导入AI识别工具，如果失败则优雅降级
try:
    from app.utils.mmpose_helper import predict_lateral_landmarks, predict_frontal_landmarks
    from app.utils.insightface_helper import extract_frontal_landmarks_106, extract_lip_contours
    AI_AVAILABLE = True
    print('[AI服务] ✅ AI识别库已加载')
except ImportError as e:
    AI_AVAILABLE = False
    print(f'[AI服务] ⚠️ AI识别库未安装，将跳过自动识别: {e}')
    # 定义空函数以避免调用时出错
    def predict_lateral_landmarks(*args, **kwargs):
        return []
    def predict_frontal_landmarks(*args, **kwargs):
        return []
    def extract_frontal_landmarks_106(*args, **kwargs):
        return {'success': False, 'landmarks': [], 'message': 'AI库未安装'}
    def extract_lip_contours(*args, **kwargs):
        return {'success': False, 'message': 'AI库未安装'}


def auto_process_facial_image(oral_image_id):
    """
    自动处理面部图片：根据photo_type调用相应的AI识别
    
    Args:
        oral_image_id: OralImage的ID
    """
    try:
        oral_image = OralImage.query.get(oral_image_id)
        if not oral_image:
            print(f'[AI自动识别] 图片不存在: {oral_image_id}')
            return False
        
        if oral_image.image_type != 'facial':
            print(f'[AI自动识别] 不是面部图片，跳过: {oral_image_id}')
            return False
        
        # 更新状态为处理中
        oral_image.ai_processing_status = 'processing'
        db.session.commit()
        
        # 获取图片绝对路径
        basedir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        static_dir = os.path.join(basedir, 'static')
        img_path = os.path.join(static_dir, oral_image.image_path)
        
        if not os.path.exists(img_path):
            print(f'[AI自动识别] 图片文件不存在: {img_path}')
            oral_image.ai_processing_status = 'failed'
            db.session.commit()
            return False
        
        photo_type = oral_image.photo_type
        image_id_str = str(oral_image.id)
        
        # 获取或创建FacialAnnotation
        facial_annotation = FacialAnnotation.query.filter_by(patient_id=oral_image.patient_id).first()
        if not facial_annotation:
            facial_annotation = FacialAnnotation(patient_id=oral_image.patient_id)
            db.session.add(facial_annotation)
            db.session.flush()
        
        # 加载现有标注数据
        annotations_by_image = {}
        if facial_annotation.annotations_by_type:
            try:
                annotations_by_image = json.loads(facial_annotation.annotations_by_type)
            except:
                annotations_by_image = {}
        
        # 确保当前图片有标注数据对象
        if image_id_str not in annotations_by_image:
            annotations_by_image[image_id_str] = {
                'landmark_points': [],
                'annotation_data': {},
                'photo_type': photo_type,
                'lip_contours': None
            }
        
        landmarks_added = False
        
        # 根据photo_type调用相应的AI识别
        if photo_type == 'frontal':
            # 正面照：使用MMPose正脸模型识别颧骨点（前两个点），使用106点模型识别其他点
            all_landmarks = []
            
            # 1. 使用MMPose正脸模型识别颧骨点（前两个点）
            try:
                mmpose_landmarks = predict_frontal_landmarks(img_path)
                if mmpose_landmarks:
                    # 只取前两个点（颧骨点）
                    cheekbone_points = [lm for lm in mmpose_landmarks if lm['name'] in ['左颧骨点', '右颧骨点']]
                    if cheekbone_points:
                        all_landmarks.extend(cheekbone_points)
                        print(f'[AI自动识别] MMPose识别颧骨点成功: {len(cheekbone_points)}个点')
            except Exception as e:
                print(f'[AI自动识别] MMPose识别颧骨点失败: {str(e)}')
            
            # 2. 使用106点模型识别其他特征点（瞳孔、下颌角、嘴角、颏点）
            result = extract_frontal_landmarks_106(img_path)
            if result['success'] and result['landmarks']:
                # 排除颧骨点（因为已经用MMPose识别了）
                other_points = [lm for lm in result['landmarks'] if lm['name'] not in ['左颧骨点', '右颧骨点']]
                if other_points:
                    all_landmarks.extend(other_points)
                    print(f'[AI自动识别] InsightFace识别其他点成功: {len(other_points)}个点')
            
            if all_landmarks:
                annotations_by_image[image_id_str]['landmark_points'] = all_landmarks
                landmarks_added = True
                print(f'[AI自动识别] 正面照识别成功: 共{len(all_landmarks)}个特征点（颧骨点来自MMPose，其他点来自InsightFace）')
            
        elif photo_type == 'lateral':
            # 侧面照：使用MMPose模型
            landmarks = predict_lateral_landmarks(img_path)
            if landmarks:
                annotations_by_image[image_id_str]['landmark_points'] = landmarks
                landmarks_added = True
                print(f'[AI自动识别] 侧面照识别成功: {len(landmarks)}个特征点')
            
        elif photo_type == 'smile':
            # 微笑照：提取唇缘轮廓
            result = extract_lip_contours(img_path, smooth=True)
            if result['success']:
                annotations_by_image[image_id_str]['lip_contours'] = {
                    'outer_lip': result.get('outer_lip', []),
                    'inner_lip': result.get('inner_lip', []),
                    'outer_lip_smooth': result.get('outer_lip_smooth', []),
                    'inner_lip_smooth': result.get('inner_lip_smooth', [])
                }
                print(f'[AI自动识别] 微笑照唇缘提取成功')
            else:
                print(f'[AI自动识别] 微笑照唇缘提取失败: {result.get("message", "未知错误")}')
            
            # 微笑照：使用MMPose正脸模型提取牙部特征点（后5个点）
            try:
                mmpose_landmarks = predict_frontal_landmarks(img_path)
                if mmpose_landmarks and len(mmpose_landmarks) >= 7:
                    # 取后5个点（索引2-6，对应牙部特征点1-5）
                    teeth_points = mmpose_landmarks[2:7]
                    if teeth_points:
                        # 确保landmark_points存在，并移除已有的牙部特征点（避免重复）
                        if 'landmark_points' not in annotations_by_image[image_id_str]:
                            annotations_by_image[image_id_str]['landmark_points'] = []
                        # 移除已有的牙部特征点（名称以"牙部特征点"开头）
                        existing_landmarks = annotations_by_image[image_id_str]['landmark_points']
                        annotations_by_image[image_id_str]['landmark_points'] = [
                            lm for lm in existing_landmarks 
                            if not lm.get('name', '').startswith('牙部特征点')
                        ]
                        # 添加新的牙部特征点
                        annotations_by_image[image_id_str]['landmark_points'].extend(teeth_points)
                        landmarks_added = True
                        print(f'[AI自动识别] 微笑照牙部特征点提取成功（MMPose）: {len(teeth_points)}个特征点')
                    else:
                        print(f'[AI自动识别] 微笑照MMPose未检测到足够的特征点（需要至少7个，实际{len(mmpose_landmarks)}个）')
                else:
                    print(f'[AI自动识别] 微笑照MMPose识别失败或特征点不足（需要至少7个）')
            except Exception as e:
                print(f'[AI自动识别] 微笑照牙部特征点提取异常: {str(e)}')
                import traceback
                traceback.print_exc()
        
        # 保存标注数据
        facial_annotation.annotations_by_type = json.dumps(annotations_by_image, ensure_ascii=False)
        
        # 更新状态为已完成
        oral_image.ai_processing_status = 'completed'
        db.session.commit()
        
        print(f'[AI自动识别] 图片 {oral_image_id} ({photo_type}) 处理完成')
        return True
        
    except Exception as e:
        print(f'[AI自动识别] 处理失败: {str(e)}')
        import traceback
        traceback.print_exc()
        
        # 更新状态为失败
        try:
            oral_image = OralImage.query.get(oral_image_id)
            if oral_image:
                oral_image.ai_processing_status = 'failed'
                db.session.commit()
        except:
            pass
        
        return False


