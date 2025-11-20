"""
InsightFace辅助工具
用于自动提取106点关键点并获取嘴唇边缘
"""
import cv2
import numpy as np
from scipy.interpolate import splprep, splev

# 全局变量存储模型（避免重复加载）
_face_app = None

# InsightFace 106点关键点索引（嘴唇部分）
# 根据实际标注确认的索引
OUTER_LIP_INDICES = [52, 55, 56, 53, 59, 58, 61, 68, 67, 71, 63, 64]  # 外唇，按顺序首尾连接
INNER_LIP_INDICES = [65, 54, 60, 57, 69, 70, 62, 66, 65]  # 内唇，按顺序首尾连接（65出现两次表示闭合）

# 正面照特征点映射（106点索引 -> 特征点名称）
# 注意：这些索引对应的是图像左右，需要根据x坐标转换为医学标准
# 注意：颧骨点由MMPose正脸模型识别（前两个点），不在此映射中
# 106点模型标准索引：
# - 0: 颏点
# - 16: 左下颌角点
# - 18: 右下颌角点
# - 38: 左瞳孔中心点
# - 88: 右瞳孔中心点
# - 52: 左嘴角点
# - 61: 右嘴角点
FRONTAL_106_MAPPING = {
    38: '左瞳孔中心点',  # 需要根据x坐标判断
    88: '右瞳孔中心点',  # 需要根据x坐标判断
    16: '左下颌角点',    # 需要根据x坐标判断
    18: '右下颌角点',    # 需要根据x坐标判断
    52: '左嘴角点',      # 需要根据x坐标判断
    61: '右嘴角点',      # 需要根据x坐标判断
    0: '颏点'           # 不需要判断左右
}


def init_face_analyzer():
    """初始化InsightFace人脸分析器（单例模式）"""
    global _face_app
    
    if _face_app is not None:
        return _face_app
    
    try:
        import insightface
        from insightface.app import FaceAnalysis
        
        # 初始化人脸分析器，启用106点关键点
        # 如果有GPU可换 'CUDAExecutionProvider'
        _face_app = FaceAnalysis(providers=['CPUExecutionProvider'])
        # 使用更小的检测尺寸，提高检测敏感度
        # 如果检测不到，可以尝试 (320, 320) 或 (1280, 1280)
        _face_app.prepare(ctx_id=0, det_size=(320, 320))
        
        print('[InsightFace] 模型初始化成功')
        return _face_app
    except ImportError as e:
        print(f'[InsightFace] 导入失败: {str(e)}')
        print('[InsightFace] 请安装: pip install insightface==0.8.3')
        raise
    except Exception as e:
        print(f'[InsightFace] 初始化失败: {str(e)}')
        import traceback
        traceback.print_exc()
        raise


def extract_teeth_landmarks(image_path):
    """
    提取5个牙部特征点（用于微笑照）
    
    参数:
        image_path: 图片路径（绝对路径）
    
    返回:
        result: 字典，包含以下字段：
            - 'success': bool, 是否成功
            - 'message': str, 消息
            - 'teeth_landmarks': list, 牙部特征点，格式为 [{'name': '上中切牙中点', 'x': 0.5, 'y': 0.4}, ...]（相对坐标）
    """
    try:
        app = init_face_analyzer()
        
        img = cv2.imread(image_path)
        if img is None:
            return {
                'success': False,
                'message': f'无法读取图片: {image_path}'
            }
        
        img_height, img_width = img.shape[:2]
        
        # 检测人脸 + 关键点
        faces = app.get(img)
        
        if len(faces) == 0:
            return {
                'success': False,
                'message': '未检测到人脸'
            }
        
        face = faces[0]
        landmarks = face.landmark_2d_106
        
        if landmarks is None or len(landmarks) < 106:
            return {
                'success': False,
                'message': f'关键点数量不足（{len(landmarks) if landmarks is not None else 0} < 106）'
            }
        
        # 提取牙部特征点
        # 基于内唇和外唇的位置，估算牙部特征点位置
        # 上中切牙中点：内唇上边缘中点
        # 下中切牙中点：内唇下边缘中点
        # 左上第一磨牙：左侧嘴角附近
        # 右上第一磨牙：右侧嘴角附近
        # 下第一磨牙中点：下唇内侧中点
        
        inner_lip_points = np.array([landmarks[i] for i in INNER_LIP_INDICES if i < len(landmarks)])
        outer_lip_points = np.array([landmarks[i] for i in OUTER_LIP_INDICES if i < len(landmarks)])
        
        if len(inner_lip_points) == 0 or len(outer_lip_points) == 0:
            return {
                'success': False,
                'message': '无法提取唇部关键点'
            }
        
        # 计算内唇的上边缘和下边缘
        inner_top = inner_lip_points[np.argmin(inner_lip_points[:, 1])]  # y最小（最上）
        inner_bottom = inner_lip_points[np.argmax(inner_lip_points[:, 1])]  # y最大（最下）
        inner_left = inner_lip_points[np.argmin(inner_lip_points[:, 0])]  # x最小（最左）
        inner_right = inner_lip_points[np.argmax(inner_lip_points[:, 0])]  # x最大（最右）
        
        # 计算外唇的左右嘴角
        outer_left = outer_lip_points[np.argmin(outer_lip_points[:, 0])]
        outer_right = outer_lip_points[np.argmax(outer_lip_points[:, 0])]
        
        # 估算5个牙部特征点
        teeth_landmarks = []
        
        # 1. 牙部特征点1：内唇上边缘中点
        teeth_landmarks.append({
            'name': '牙部特征点1',
            'x': float(inner_top[0] / img_width),
            'y': float(inner_top[1] / img_height)
        })
        
        # 2. 牙部特征点2：内唇下边缘中点
        teeth_landmarks.append({
            'name': '牙部特征点2',
            'x': float(inner_bottom[0] / img_width),
            'y': float(inner_bottom[1] / img_height)
        })
        
        # 3. 牙部特征点3：左侧嘴角内侧
        teeth_landmarks.append({
            'name': '牙部特征点3',
            'x': float((inner_left[0] + outer_left[0]) / 2 / img_width),
            'y': float((inner_left[1] + outer_left[1]) / 2 / img_height)
        })
        
        # 4. 牙部特征点4：右侧嘴角内侧
        teeth_landmarks.append({
            'name': '牙部特征点4',
            'x': float((inner_right[0] + outer_right[0]) / 2 / img_width),
            'y': float((inner_right[1] + outer_right[1]) / 2 / img_height)
        })
        
        # 5. 牙部特征点5：下唇内侧中点（稍微偏下）
        teeth_landmarks.append({
            'name': '牙部特征点5',
            'x': float(inner_bottom[0] / img_width),
            'y': float((inner_bottom[1] + 10) / img_height)  # 稍微偏下
        })
        
        return {
            'success': True,
            'message': f'成功提取5个牙部特征点',
            'teeth_landmarks': teeth_landmarks
        }
        
    except Exception as e:
        error_msg = f'提取牙部特征点失败: {str(e)}'
        print(f'[InsightFace] {error_msg}')
        import traceback
        traceback.print_exc()
        return {
            'success': False,
            'message': error_msg
        }

def extract_lip_contours(image_path, smooth=True):
    """
    提取嘴唇边缘轮廓
    
    参数:
        image_path: 图片路径（绝对路径）
        smooth: 是否使用B样条平滑拟合（默认True）
    
    返回:
        result: 字典，包含以下字段：
            - 'success': bool, 是否成功
            - 'message': str, 消息
            - 'outer_lip': list, 外唇轮廓点，格式为 [{'x': 0.5, 'y': 0.4}, ...]（相对坐标）
            - 'inner_lip': list, 内唇轮廓点，格式同上
            - 'outer_lip_smooth': list, 平滑后的外唇轮廓点（如果smooth=True）
            - 'inner_lip_smooth': list, 平滑后的内唇轮廓点（如果smooth=True）
    """
    try:
        # 初始化模型
        app = init_face_analyzer()
        
        # 读取图片
        img = cv2.imread(image_path)
        if img is None:
            return {
                'success': False,
                'message': f'无法读取图片: {image_path}'
            }
        
        img_height, img_width = img.shape[:2]
        
        # 检测人脸 + 关键点
        faces = app.get(img)
        
        print(f'[InsightFace] 检测到 {len(faces)} 张人脸')
        
        if len(faces) == 0:
            return {
                'success': False,
                'message': '未检测到人脸'
            }
        
        if len(faces) > 1:
            print(f'[InsightFace] 警告：检测到 {len(faces)} 张人脸，使用第一张')
        
        # 使用第一张人脸
        face = faces[0]
        
        # 获取关键点（106点）- 使用 landmark_2d_106 而不是 kps
        landmarks = face.landmark_2d_106  # shape: (106, 2)
        
        print(f'[InsightFace] 关键点形状: {landmarks.shape if landmarks is not None else "None"}')
        print(f'[InsightFace] 关键点数量: {len(landmarks) if landmarks is not None else 0}')
        
        if landmarks is None:
            return {
                'success': False,
                'message': '未获取到关键点数据'
            }
        
        if len(landmarks) < 84:
            return {
                'success': False,
                'message': f'关键点数量不足（{len(landmarks)} < 84），无法提取唇缘'
            }
        
        # 检查关键点是否有效（坐标不为0）
        valid_landmarks = np.sum((landmarks[:, 0] > 0) & (landmarks[:, 1] > 0))
        print(f'[InsightFace] 有效关键点数量: {valid_landmarks}/{len(landmarks)}')
        
        # 提取外唇和内唇关键点（按照用户提供的顺序）
        max_index = len(landmarks) - 1
        
        # 外唇索引（去重并保持顺序）
        outer_indices = [i for i in OUTER_LIP_INDICES if i <= max_index]
        # 内唇索引（去重，但保留最后一个65用于闭合）
        inner_indices_unique = []
        seen = set()
        for i in INNER_LIP_INDICES:
            if i <= max_index:
                if i not in seen or i == INNER_LIP_INDICES[-1]:  # 允许最后一个65重复（闭合）
                    inner_indices_unique.append(i)
                    seen.add(i)
        inner_indices = inner_indices_unique
        
        print(f'[InsightFace] 外唇索引: {outer_indices} (共{len(outer_indices)}个)')
        print(f'[InsightFace] 内唇索引: {inner_indices} (共{len(inner_indices)}个)')
        
        if not outer_indices or not inner_indices:
            return {
                'success': False,
                'message': f'关键点索引超出范围（最大索引: {max_index}）'
            }
        
        # 按照指定顺序提取点
        outer_lip_points = np.array([landmarks[i] for i in outer_indices])  # shape: (N, 2)
        inner_lip_points = np.array([landmarks[i] for i in inner_indices])  # shape: (M, 2)
        
        # 检查提取的点是否有效（坐标不为0）
        outer_valid = np.sum((outer_lip_points[:, 0] > 0) & (outer_lip_points[:, 1] > 0))
        inner_valid = np.sum((inner_lip_points[:, 0] > 0) & (inner_lip_points[:, 1] > 0))
        
        print(f'[InsightFace] 外唇有效点: {outer_valid}/{len(outer_lip_points)}')
        print(f'[InsightFace] 内唇有效点: {inner_valid}/{len(inner_lip_points)}')
        
        if outer_valid == 0 and inner_valid == 0:
            return {
                'success': False,
                'message': '提取的唇缘关键点坐标无效（全为0）'
            }
        
        # 转换为相对坐标
        outer_lip_relative = [
            {'x': float(pt[0] / img_width), 'y': float(pt[1] / img_height)}
            for pt in outer_lip_points if pt[0] > 0 and pt[1] > 0
        ]
        
        inner_lip_relative = [
            {'x': float(pt[0] / img_width), 'y': float(pt[1] / img_height)}
            for pt in inner_lip_points if pt[0] > 0 and pt[1] > 0
        ]
        
        if len(outer_lip_relative) == 0 and len(inner_lip_relative) == 0:
            return {
                'success': False,
                'message': '提取的唇缘关键点坐标无效（过滤后无有效点）'
            }
        
        result = {
            'success': True,
            'message': f'成功提取唇缘轮廓（外唇{len(outer_lip_relative)}点，内唇{len(inner_lip_relative)}点）',
            'outer_lip': outer_lip_relative,
            'inner_lip': inner_lip_relative
        }
        
        # 如果需要平滑拟合
        if smooth:
            try:
                # 平滑外唇
                outer_smooth = smooth_contour(outer_lip_points, num_points=100)
                outer_smooth_relative = [
                    {'x': float(pt[0] / img_width), 'y': float(pt[1] / img_height)}
                    for pt in outer_smooth
                ]
                
                # 平滑内唇
                inner_smooth = smooth_contour(inner_lip_points, num_points=80)
                inner_smooth_relative = [
                    {'x': float(pt[0] / img_width), 'y': float(pt[1] / img_height)}
                    for pt in inner_smooth
                ]
                
                result['outer_lip_smooth'] = outer_smooth_relative
                result['inner_lip_smooth'] = inner_smooth_relative
                result['message'] += '（已平滑）'
            except Exception as e:
                print(f'[InsightFace] 平滑拟合失败: {str(e)}')
                # 平滑失败不影响基本结果
        
        print(f'[InsightFace] {result["message"]}')
        return result
        
    except Exception as e:
        error_msg = f'提取唇缘失败: {str(e)}'
        print(f'[InsightFace] {error_msg}')
        import traceback
        traceback.print_exc()
        return {
            'success': False,
            'message': error_msg
        }


def extract_frontal_landmarks_106(image_path):
    """
    使用106点模型提取正面照特征点
    
    参数:
        image_path: 图片路径（绝对路径）
    
    返回:
        result: 字典，包含以下字段：
            - 'success': bool, 是否成功
            - 'message': str, 消息
            - 'landmarks': list, 特征点列表，格式为 [{'name': '左瞳孔中心点', 'x': 0.5, 'y': 0.4}, ...]（相对坐标，医学标准）
    """
    try:
        app = init_face_analyzer()
        
        img = cv2.imread(image_path)
        if img is None:
            return {
                'success': False,
                'message': f'无法读取图片: {image_path}'
            }
        
        img_height, img_width = img.shape[:2]
        
        # 检测人脸 + 关键点
        faces = app.get(img)
        
        if len(faces) == 0:
            return {
                'success': False,
                'message': '未检测到人脸'
            }
        
        face = faces[0]
        landmarks = face.landmark_2d_106
        
        if landmarks is None or len(landmarks) < 106:
            return {
                'success': False,
                'message': f'关键点数量不足（{len(landmarks) if landmarks is not None else 0} < 106）'
            }
        
        # 提取特征点
        extracted_landmarks = []
        
        # 先提取所有点（包括需要判断左右的点）
        temp_landmarks = {}
        for idx, landmark_name in FRONTAL_106_MAPPING.items():
            if idx < len(landmarks):
                kpt = landmarks[idx]
                if kpt[0] > 0 and kpt[1] > 0:
                    temp_landmarks[landmark_name] = {
                        'x': float(kpt[0] / img_width),
                        'y': float(kpt[1] / img_height),
                        'abs_x': kpt[0]  # 保存绝对x坐标用于判断左右
                    }
        
        # 对于左右对称的特征点，根据x坐标转换为医学标准
        # 医学标准：图像左侧（x小）= 右（患者右侧），图像右侧（x大）= 左（患者左侧）
        # 如果模型输出的索引38对应"左瞳孔"，但实际在图像左侧（x小），则需要交换为"右瞳孔"
        
        # 瞳孔点（索引38=左瞳孔，94=右瞳孔）
        if '左瞳孔中心点' in temp_landmarks and '右瞳孔中心点' in temp_landmarks:
            left_eye = temp_landmarks['左瞳孔中心点']
            right_eye = temp_landmarks['右瞳孔中心点']
            # 如果"左瞳孔"的x坐标小于"右瞳孔"，说明"左瞳孔"在图像左侧，需要交换
            if left_eye['abs_x'] < right_eye['abs_x']:
                # 交换名称和坐标
                temp_landmarks['左瞳孔中心点'], temp_landmarks['右瞳孔中心点'] = \
                    temp_landmarks['右瞳孔中心点'], temp_landmarks['左瞳孔中心点']
                print(f'[InsightFace] (正面106点) 交换瞳孔点：左瞳孔x={left_eye["abs_x"]:.1f}, 右瞳孔x={right_eye["abs_x"]:.1f}')
        
        # 下颌角点（索引16=左下颌角，18=右下颌角）
        if '左下颌角点' in temp_landmarks and '右下颌角点' in temp_landmarks:
            left_jaw = temp_landmarks['左下颌角点']
            right_jaw = temp_landmarks['右下颌角点']
            # 如果"左下颌角"的x坐标小于"右下颌角"，说明"左下颌角"在图像左侧，需要交换
            if left_jaw['abs_x'] < right_jaw['abs_x']:
                temp_landmarks['左下颌角点'], temp_landmarks['右下颌角点'] = \
                    temp_landmarks['右下颌角点'], temp_landmarks['左下颌角点']
                print(f'[InsightFace] (正面106点) 交换下颌角点：左下颌角x={left_jaw["abs_x"]:.1f}, 右下颌角x={right_jaw["abs_x"]:.1f}')
        
        # 嘴角点（索引52=左嘴角，61=右嘴角）
        if '左嘴角点' in temp_landmarks and '右嘴角点' in temp_landmarks:
            left_corner = temp_landmarks['左嘴角点']
            right_corner = temp_landmarks['右嘴角点']
            # 如果"左嘴角"的x坐标小于"右嘴角"，说明"左嘴角"在图像左侧，需要交换
            if left_corner['abs_x'] < right_corner['abs_x']:
                temp_landmarks['左嘴角点'], temp_landmarks['右嘴角点'] = \
                    temp_landmarks['右嘴角点'], temp_landmarks['左嘴角点']
                print(f'[InsightFace] (正面106点) 交换嘴角点：左嘴角x={left_corner["abs_x"]:.1f}, 右嘴角x={right_corner["abs_x"]:.1f}')
        
        # 注意：颧骨点由MMPose正脸模型识别，不在此处理
        
        # 转换为最终格式（移除abs_x）
        for landmark_name, landmark_data in temp_landmarks.items():
            extracted_landmarks.append({
                'name': landmark_name,
                'x': landmark_data['x'],
                'y': landmark_data['y']
            })
        
        print(f'[InsightFace] (正面106点) 成功提取 {len(extracted_landmarks)} 个特征点')
        return {
            'success': True,
            'message': f'成功提取 {len(extracted_landmarks)} 个正面特征点',
            'landmarks': extracted_landmarks
        }
        
    except Exception as e:
        error_msg = f'提取正面特征点失败: {str(e)}'
        print(f'[InsightFace] {error_msg}')
        import traceback
        traceback.print_exc()
        return {
            'success': False,
            'message': error_msg
        }


def smooth_contour(points, num_points=100):
    """
    使用B样条平滑拟合轮廓
    
    参数:
        points: numpy数组，shape为 (N, 2)
        num_points: 平滑后的点数
    
    返回:
        smooth_points: numpy数组，shape为 (num_points, 2)
    """
    # 确保输入是numpy数组
    points = np.array(points, dtype=np.float32)
    
    # 分离x和y坐标
    x = points[:, 0]
    y = points[:, 1]
    
    # 使用B样条拟合（s=0表示精确通过所有点）
    tck, u = splprep([x, y], s=0, per=False)
    
    # 生成新的均匀分布的点
    u_new = np.linspace(0, 1, num_points)
    x_new, y_new = splev(u_new, tck)
    
    # 组合成点数组
    smooth_points = np.vstack([x_new, y_new]).T.astype(np.float32)
    
    return smooth_points


def visualize_all_landmarks(image_path, output_path=None):
    """
    可视化所有106个关键点并标注索引（用于调试）
    
    参数:
        image_path: 输入图片路径
        output_path: 输出图片路径（如果为None，则显示图片）
    """
    try:
        app = init_face_analyzer()
        
        img = cv2.imread(image_path)
        if img is None:
            print(f'[可视化] 无法读取图片: {image_path}')
            return
        
        img_height, img_width = img.shape[:2]
        
        # 检测人脸
        faces = app.get(img)
        if len(faces) == 0:
            print('[可视化] 未检测到人脸')
            return
        
        face = faces[0]
        landmarks = face.landmark_2d_106
        
        if landmarks is None or len(landmarks) < 106:
            print(f'[可视化] 关键点数量不足: {len(landmarks) if landmarks is not None else 0}')
            return
        
        # 绘制所有关键点并标注索引
        # 用不同颜色区分不同区域
        for i, pt in enumerate(landmarks):
            x, y = int(pt[0]), int(pt[1])
            
            # 根据实际确认的索引选择颜色
            if i in OUTER_LIP_INDICES:  # 外唇
                color = (0, 0, 255)  # 红色 - 外唇
                radius = 2
            elif i in INNER_LIP_INDICES:  # 内唇
                color = (255, 0, 255)  # 洋红色 - 内唇
                radius = 2
            else:
                color = (0, 255, 0)  # 绿色 - 其他点
                radius = 1
            
            # 绘制点（小点）
            cv2.circle(img, (x, y), radius, color, -1)
            cv2.circle(img, (x, y), radius + 1, (255, 255, 255), 1)  # 白色边框
            
            # 标注索引 - 小字体，统一放在点正下方
            text = str(i)
            font_scale = 0.3  # 小字体
            thickness = 1
            font = cv2.FONT_HERSHEY_SIMPLEX
            
            # 获取文字尺寸
            (text_width, text_height), baseline = cv2.getTextSize(text, font, font_scale, thickness)
            
            # 计算文字位置（统一放在点正下方）
            text_x = x - text_width // 2  # 居中对齐
            text_y = y + radius + text_height + 5  # 点在文字上方
            
            # 确保文字在图片范围内
            if text_x < 0:
                text_x = 0
            if text_x + text_width > img_width:
                text_x = img_width - text_width
            if text_y > img_height:
                text_y = y - radius - 5  # 如果下方超出，放在上方
            
            # 计算连接线的终点（文字中心）
            line_end_x = text_x + text_width // 2
            line_end_y = text_y - text_height // 2
            
            # 绘制连接线（细线，从点到文字）
            cv2.line(img, (x, y), (line_end_x, line_end_y), (255, 255, 255), 1)
            
            # 绘制文字（黑色）
            cv2.putText(img, text, (text_x, text_y), 
                       font, font_scale, (0, 0, 0), thickness)
        
        # 添加图例
        legend_y = 30
        cv2.rectangle(img, (5, 5), (500, 90), (0, 0, 0), -1)  # 黑色背景
        cv2.putText(img, 'Green: Other points', (10, legend_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        cv2.putText(img, f'Red: Outer lip {OUTER_LIP_INDICES}', (10, legend_y + 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(img, f'Magenta: Inner lip {INNER_LIP_INDICES}', (10, legend_y + 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 255), 2)
        
        if output_path:
            cv2.imwrite(output_path, img)
            print(f'[可视化] 已保存到: {output_path}')
        else:
            cv2.imshow("All 106 Landmarks", img)
            cv2.waitKey(0)
            cv2.destroyAllWindows()
            
    except Exception as e:
        print(f'[可视化] 错误: {str(e)}')
        import traceback
        traceback.print_exc()

def visualize_lip_contours(image_path, output_path=None):
    """
    可视化唇缘轮廓（用于调试）
    
    参数:
        image_path: 输入图片路径
        output_path: 输出图片路径（如果为None，则显示图片）
    """
    result = extract_lip_contours(image_path, smooth=True)
    
    if not result['success']:
        print(f'[可视化] {result["message"]}')
        return
    
    # 读取图片
    img = cv2.imread(image_path)
    img_height, img_width = img.shape[:2]
    
    # 绘制原始外唇
    if 'outer_lip' in result:
        outer_points = np.array([
            [int(pt['x'] * img_width), int(pt['y'] * img_height)]
            for pt in result['outer_lip']
        ], dtype=np.int32)
        cv2.polylines(img, [outer_points], isClosed=True, color=(0, 255, 0), thickness=2)
    
    # 绘制原始内唇
    if 'inner_lip' in result:
        inner_points = np.array([
            [int(pt['x'] * img_width), int(pt['y'] * img_height)]
            for pt in result['inner_lip']
        ], dtype=np.int32)
        cv2.polylines(img, [inner_points], isClosed=True, color=(0, 0, 255), thickness=2)
    
    # 绘制平滑后的外唇
    if 'outer_lip_smooth' in result:
        outer_smooth_points = np.array([
            [int(pt['x'] * img_width), int(pt['y'] * img_height)]
            for pt in result['outer_lip_smooth']
        ], dtype=np.int32)
        cv2.polylines(img, [outer_smooth_points], isClosed=True, color=(0, 255, 255), thickness=2)
    
    # 绘制平滑后的内唇
    if 'inner_lip_smooth' in result:
        inner_smooth_points = np.array([
            [int(pt['x'] * img_width), int(pt['y'] * img_height)]
            for pt in result['inner_lip_smooth']
        ], dtype=np.int32)
        cv2.polylines(img, [inner_smooth_points], isClosed=True, color=(255, 0, 255), thickness=2)
    
    if output_path:
        cv2.imwrite(output_path, img)
        print(f'[可视化] 已保存到: {output_path}')
    else:
        cv2.imshow("Lip Contour", img)
        cv2.waitKey(0)
        cv2.destroyAllWindows()

