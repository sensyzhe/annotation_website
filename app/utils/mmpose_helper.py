"""
MMPose辅助标注工具
用于自动检测侧面照特征点
"""
import sys
import os

# 导入mmpose相关模块（现在在openmmlab环境中运行，应该都可用）
import cv2
import numpy as np
import torch
import mmcv
from mmcv import imread
import mmengine
from mmengine.registry import init_default_scope

from mmpose.apis import inference_topdown
from mmpose.apis import init_model as init_pose_estimator
from mmpose.evaluation.functional import nms
from mmpose.structures import merge_data_samples

from mmdet.apis import inference_detector, init_detector

# 特征点映射关系（模型输出的索引 -> 我们的特征点名称）
LATERAL_LANDMARK_MAPPING = {
    0: '眉间点',      # G
    1: '鼻顶点',      # Prn
    2: '鼻小柱点',    # Cm
    3: '鼻中隔下点',  # Sn
    4: '上口点',      # Stms
    5: '下口点',      # Stmi
    6: '下唇缘点',    # LL'
    7: '颏唇沟点',    # Si
    8: '软组织颏顶点'  # Gn'
}

FRONTAL_LANDMARK_MAPPING = {
    0: '左颧骨点',
    1: '右颧骨点',
    2: '牙部特征点1',
    3: '牙部特征点2',
    4: '牙部特征点3',
    5: '牙部特征点4',
    6: '牙部特征点5'
}

# 全局变量存储模型（避免重复加载）
_detector = None
_pose_estimator = None
_device = None

_frontal_detector = None
_frontal_pose_estimator = None
_frontal_device = None


def init_models():
    """初始化检测器和姿态估计器（单例模式）"""
    global _detector, _pose_estimator, _device
    
    if _detector is not None and _pose_estimator is not None:
        return _detector, _pose_estimator, _device
    
    # 有 GPU 就用 GPU，没有就用 CPU
    _device = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
    print(f'[MMPose] 使用设备: {_device}')
    
    try:
        import os
        # 获取项目根目录（mmpose文件夹所在目录）
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(current_dir))
        mmpose_dir = os.path.join(project_root, 'mmpose')
        
        # 初始化检测器
        detector_config = os.path.join(mmpose_dir, 'mmpose_data/rtmdet_celian.py')
        detector_checkpoint = os.path.join(mmpose_dir, 'mmpose_data/checkpoint/rtmdet_celian.pth')
        
        _detector = init_detector(
            detector_config,
            detector_checkpoint,
            device=_device
        )
        
        # 初始化姿态估计器
        pose_config = os.path.join(mmpose_dir, 'mmpose_data/rtmpose_celian.py')
        pose_checkpoint = os.path.join(mmpose_dir, 'mmpose_data/checkpoint/rtmpose_celian.pth')
        
        _pose_estimator = init_pose_estimator(
            pose_config,
            pose_checkpoint,
            device=_device,
            cfg_options={'model': {'test_cfg': {'output_heatmaps': True}}}
        )
        
        init_default_scope(_detector.cfg.get('default_scope', 'mmdet'))
        
        print('[MMPose] 模型加载成功')
        return _detector, _pose_estimator, _device
    except Exception as e:
        print(f'[MMPose] 模型加载失败: {str(e)}')
        import traceback
        traceback.print_exc()
        raise


def init_frontal_models():
    """初始化正脸/微笑检测模型（单例模式）"""
    global _frontal_detector, _frontal_pose_estimator, _frontal_device

    if _frontal_detector is not None and _frontal_pose_estimator is not None:
        return _frontal_detector, _frontal_pose_estimator, _frontal_device

    _frontal_device = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
    print(f'[MMPose] (正脸) 使用设备: {_frontal_device}')

    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(current_dir))
        mmpose_dir = os.path.join(project_root, 'mmpose')

        detector_config = os.path.join(mmpose_dir, 'mmpose_data/rtmdet_zhenglian.py')
        detector_checkpoint = os.path.join(mmpose_dir, 'mmpose_data/checkpoint/rtmdet_zhenglian.pth')

        _frontal_detector = init_detector(
            detector_config,
            detector_checkpoint,
            device=_frontal_device
        )

        pose_config = os.path.join(mmpose_dir, 'mmpose_data/rtmpose_zhenglian.py')
        pose_checkpoint = os.path.join(mmpose_dir, 'mmpose_data/checkpoint/rtmpose_zhenglian.pth')

        _frontal_pose_estimator = init_pose_estimator(
            pose_config,
            pose_checkpoint,
            device=_frontal_device,
            cfg_options={'model': {'test_cfg': {'output_heatmaps': True}}}
        )

        init_default_scope(_frontal_detector.cfg.get('default_scope', 'mmdet'))
        print('[MMPose] 正脸模型加载成功')
        return _frontal_detector, _frontal_pose_estimator, _frontal_device
    except Exception as e:
        print(f'[MMPose] 正脸模型加载失败: {str(e)}')
        import traceback
        traceback.print_exc()
        raise


def predict_lateral_landmarks(image_path, confidence_threshold=0.5):
    """
    预测侧面照特征点
    
    参数:
        image_path: 图片路径（绝对路径）
        confidence_threshold: 检测置信度阈值
    
    返回:
        landmarks: 字典列表，格式为 [{'name': '眉间点', 'x': 0.5, 'y': 0.4}, ...]
                  坐标是相对坐标（0-1之间）
        如果检测失败，返回空列表
    """
    try:
        # 初始化模型
        detector, pose_estimator, device = init_models()
        
        # 读取图片获取尺寸
        img = cv2.imread(image_path)
        if img is None:
            print(f'[MMPose] 无法读取图片: {image_path}')
            return []
        
        img_height, img_width = img.shape[:2]
        
        # 获取目标检测预测结果
        detect_result = inference_detector(detector, image_path)
        
        # 处理检测结果
        pred_instance = detect_result.pred_instances.cpu().numpy()
        bboxes = np.concatenate((pred_instance.bboxes, pred_instance.scores[:, None]), axis=1)
        bboxes = bboxes[np.logical_and(pred_instance.labels == 0, pred_instance.scores > confidence_threshold)]
        
        if len(bboxes) == 0:
            print(f'[MMPose] 未检测到目标，置信度阈值: {confidence_threshold}')
            return []
        
        # NMS处理
        bboxes = bboxes[nms(bboxes, 0.3)][:, :4].astype('int')
        
        if len(bboxes) == 0:
            print(f'[MMPose] NMS后无有效检测框')
            return []
        
        # 姿态估计（只使用第一个检测框）
        pose_results = inference_topdown(pose_estimator, image_path, bboxes[:1])
        data_samples = merge_data_samples(pose_results)
        
        if len(data_samples.pred_instances.keypoints) == 0:
            print(f'[MMPose] 未检测到特征点')
            return []
        
        # 获取关键点（第一个检测框的关键点）
        keypoints = data_samples.pred_instances.keypoints[0].astype('int')
        
        # 转换为相对坐标并映射到我们的特征点名称
        landmarks = []
        for model_idx, landmark_name in LATERAL_LANDMARK_MAPPING.items():
            if model_idx < len(keypoints):
                kpt = keypoints[model_idx]
                # 检查关键点是否有效（置信度通常存储在第三个维度，如果为0可能无效）
                if kpt[0] > 0 and kpt[1] > 0:
                    # 转换为相对坐标
                    relative_x = kpt[0] / img_width
                    relative_y = kpt[1] / img_height
                    
                    landmarks.append({
                        'name': landmark_name,
                        'x': relative_x,
                        'y': relative_y
                    })
                    print(f'[MMPose] 检测到特征点: {landmark_name} ({relative_x:.3f}, {relative_y:.3f})')
        
        print(f'[MMPose] 成功检测到 {len(landmarks)} 个特征点')
        return landmarks
        
    except Exception as e:
        print(f'[MMPose] 预测失败: {str(e)}')
        import traceback
        traceback.print_exc()
        return []


def predict_frontal_landmarks(image_path, confidence_threshold=0.5):
    """
    预测正面照/微笑照特征点（共7个）
    前两个点：左/右颧骨
    后五个点：牙部特征点1-5
    """
    try:
        detector, pose_estimator, device = init_frontal_models()

        img = cv2.imread(image_path)
        if img is None:
            print(f'[MMPose] (正脸) 无法读取图片: {image_path}')
            return []

        img_height, img_width = img.shape[:2]

        detect_result = inference_detector(detector, image_path)
        pred_instance = detect_result.pred_instances.cpu().numpy()
        bboxes = np.concatenate((pred_instance.bboxes, pred_instance.scores[:, None]), axis=1)
        bboxes = bboxes[np.logical_and(pred_instance.labels == 0, pred_instance.scores > confidence_threshold)]

        if len(bboxes) == 0:
            print(f'[MMPose] (正脸) 未检测到目标，置信度阈值: {confidence_threshold}')
            return []

        bboxes = bboxes[nms(bboxes, 0.3)][:, :4].astype('int')
        if len(bboxes) == 0:
            print(f'[MMPose] (正脸) NMS后无有效检测框')
            return []

        pose_results = inference_topdown(pose_estimator, image_path, bboxes[:1])
        data_samples = merge_data_samples(pose_results)

        if len(data_samples.pred_instances.keypoints) == 0:
            print(f'[MMPose] (正脸) 未检测到特征点')
            return []

        keypoints = data_samples.pred_instances.keypoints[0].astype('int')

        landmarks = []
        for model_idx, landmark_name in FRONTAL_LANDMARK_MAPPING.items():
            if model_idx < len(keypoints):
                kpt = keypoints[model_idx]
                if kpt[0] > 0 and kpt[1] > 0:
                    relative_x = kpt[0] / img_width
                    relative_y = kpt[1] / img_height
                    landmarks.append({
                        'name': landmark_name,
                        'x': relative_x,
                        'y': relative_y
                    })
                    print(f'[MMPose] (正脸) 检测到特征点: {landmark_name} ({relative_x:.3f}, {relative_y:.3f})')

        print(f'[MMPose] (正脸) 成功检测到 {len(landmarks)} 个特征点')
        return landmarks

    except Exception as e:
        print(f'[MMPose] (正脸) 预测失败: {str(e)}')
        import traceback
        traceback.print_exc()
        return []

