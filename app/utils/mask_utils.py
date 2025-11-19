"""
Mask生成工具函数
支持多头分割（multi-label segmentation）mask生成
"""
import json
import numpy as np
import cv2
import os
from io import BytesIO


def hex_to_rgb(hex_color):
    """将hex颜色转换为RGB元组"""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 6:
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    elif len(hex_color) == 3:
        return tuple(int(hex_color[i]*2, 16) for i in range(3))
    return (0, 0, 0)


def catmull_rom_point(p0, p1, p2, p3, t):
    """Catmull-Rom样条曲线插值"""
    t2 = t * t
    t3 = t2 * t
    
    x = 0.5 * (
        (2 * p1[0]) +
        (-p0[0] + p2[0]) * t +
        (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
        (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
    )
    
    y = 0.5 * (
        (2 * p1[1]) +
        (-p0[1] + p2[1]) * t +
        (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
        (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
    )
    
    return (int(x), int(y))


def points_to_absolute(points, width, height):
    """将相对坐标转换为绝对坐标"""
    absolute_points = []
    for p in points:
        absolute_points.append([
            int(p['x'] * width),
            int(p['y'] * height)
        ])
    return absolute_points


def generate_curve_points(points, segments_per_segment=20):
    """
    从点击的点生成平滑曲线上的所有点
    使用Catmull-Rom样条曲线
    """
    if len(points) < 2:
        return points
    
    curve_points = [points[0]]  # 从第一个点开始
    
    if len(points) == 2:
        # 两个点：直线
        curve_points.append(points[1])
    elif len(points) == 3:
        # 三个点：使用Catmull-Rom曲线
        # 第一段：从points[0]到points[1]
        p0_1 = points[0]
        p1_1 = points[0]
        p2_1 = points[1]
        p3_1 = points[2]
        for j in range(1, segments_per_segment + 1):
            t = j / segments_per_segment
            point = catmull_rom_point(p0_1, p1_1, p2_1, p3_1, t)
            curve_points.append(point)
        
        # 第二段：从points[1]到points[2]
        p0_2 = points[0]
        p1_2 = points[1]
        p2_2 = points[2]
        p3_2 = points[2]
        for j in range(1, segments_per_segment + 1):
            t = j / segments_per_segment
            point = catmull_rom_point(p0_2, p1_2, p2_2, p3_2, t)
            curve_points.append(point)
    else:
        # 四个或更多点：使用Catmull-Rom样条曲线
        for i in range(len(points) - 1):
            # 获取4个控制点
            if i == 0:
                p0 = points[0]
                p1 = points[0]
                p2 = points[1]
                p3 = points[2] if len(points) > 2 else points[1]
            elif i == len(points) - 2:
                p0 = points[i - 1]
                p1 = points[i]
                p2 = points[i + 1]
                p3 = points[i + 1]
            else:
                p0 = points[i - 1]
                p1 = points[i]
                p2 = points[i + 1]
                p3 = points[i + 2]
            
            # 生成曲线段
            for j in range(1, segments_per_segment + 1):
                t = j / segments_per_segment
                point = catmull_rom_point(p0, p1, p2, p3, t)
                curve_points.append(point)
    
    return curve_points


def generate_mask_from_annotation(annotation, image_width, image_height):
    """
    从单个标注生成mask
    
    参数:
        annotation: 标注数据字典，包含：
            - points: 相对坐标点列表 [{"x": 0.1, "y": 0.2}, ...]
            - drawMode: 'polygon' 或 'freehand'
    """
    if not annotation.get('points'):
        return None
    
    # 转换为绝对坐标
    absolute_points = points_to_absolute(
        annotation['points'], 
        image_width, 
        image_height
    )
    
    # 创建mask
    mask = np.zeros((image_height, image_width), dtype=np.uint8)
    
    # 获取drawMode（可能在attributes中）
    draw_mode = annotation.get('drawMode', 'polygon')
    if not draw_mode and annotation.get('attributes'):
        try:
            attrs = json.loads(annotation['attributes']) if isinstance(annotation['attributes'], str) else annotation['attributes']
            draw_mode = attrs.get('drawMode', 'polygon')
        except:
            draw_mode = 'polygon'
    
    if draw_mode == 'freehand':
        # 曲线模式：生成平滑曲线点
        curve_points = generate_curve_points(absolute_points)
        # 闭合曲线：从最后一个点连回第一个点
        if len(curve_points) > 2:
            closed_curve_points = curve_points + [curve_points[0]]
            closed_pts = np.array(closed_curve_points, dtype=np.int32)
            # 填充闭合曲线
            cv2.fillPoly(mask, [closed_pts], color=255)
            # 描边
            cv2.polylines(mask, [closed_pts], isClosed=True, color=255, thickness=2)
        else:
            # 少于3个点，直接连线
            pts = np.array(curve_points, dtype=np.int32)
            cv2.polylines(mask, [pts], isClosed=False, color=255, thickness=3)
    else:
        # 多边形模式：直接使用点
        pts = np.array(absolute_points, dtype=np.int32)
        # 填充多边形
        cv2.fillPoly(mask, [pts], color=255)
    
    return mask


def generate_multilabel_masks(image_path, annotations_data, output_format='bytes'):
    """
    生成多头分割mask（每个类别一张二值mask）
    
    参数:
        image_path: 原始图片路径
        annotations_data: 标注数据列表，每个标注包含：
            - points: 相对坐标点列表
            - color: 颜色（hex格式，如"#198754"）
            - annotation_type: 标注类型
            - drawMode: 绘制模式（可选，在attributes中）
            - attributes: 属性JSON（可选）
        output_format: 输出格式，'bytes'（返回BytesIO对象）或'file'（保存到文件）
    
    返回:
        如果output_format='bytes'，返回字典：
        {
            'masks_by_color': {color: mask_bytes, ...},
            'masks_by_type': {annotation_type: mask_bytes, ...},
            'image_size': (width, height)
        }
        如果output_format='file'，返回保存的文件路径列表
    """
    # 读取图片获取尺寸
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"无法读取图片: {image_path}")
    
    height, width = img.shape[:2]
    
    # 按颜色分组生成mask（多头分割）
    masks_by_color = {}
    # 按标注类型分组生成mask（备用）
    masks_by_type = {}
    
    for ann in annotations_data:
        if not ann.get('points'):
            continue
        
        # 生成单个标注的mask
        mask = generate_mask_from_annotation(ann, width, height)
        if mask is None:
            continue
        
        # 按颜色分组（多头分割的核心）
        color = ann.get('color', '')
        if color:
            # 规范化颜色（去除#号，统一格式）
            color_key = color.lstrip('#').upper()
            if len(color_key) == 3:
                color_key = ''.join([c*2 for c in color_key])
            
            if color_key not in masks_by_color:
                masks_by_color[color_key] = np.zeros((height, width), dtype=np.uint8)
            
            # 合并到对应颜色的mask中
            masks_by_color[color_key] = cv2.bitwise_or(
                masks_by_color[color_key], 
                mask
            )
        
        # 按标注类型分组（备用）
        ann_type = ann.get('annotation_type', 'unknown')
        if ann_type not in masks_by_type:
            masks_by_type[ann_type] = np.zeros((height, width), dtype=np.uint8)
        
        masks_by_type[ann_type] = cv2.bitwise_or(
            masks_by_type[ann_type], 
            mask
        )
    
    if output_format == 'bytes':
        # 返回BytesIO对象
        result = {
            'masks_by_color': {},
            'masks_by_type': {},
            'image_size': (width, height)
        }
        
        # 将mask转换为PNG字节流
        for color_key, mask in masks_by_color.items():
            # 将mask编码为PNG
            _, buffer = cv2.imencode('.png', mask)
            mask_bytes = BytesIO(buffer.tobytes())
            result['masks_by_color'][color_key] = mask_bytes
        
        for ann_type, mask in masks_by_type.items():
            _, buffer = cv2.imencode('.png', mask)
            mask_bytes = BytesIO(buffer.tobytes())
            result['masks_by_type'][ann_type] = mask_bytes
        
        return result
    else:
        # 保存到文件
        image_name = os.path.basename(image_path)
        base_name = os.path.splitext(image_name)[0]
        output_dir = os.path.dirname(image_path)
        
        saved_files = []
        
        # 保存按颜色分组的mask（多头分割）
        for color_key, mask in masks_by_color.items():
            # 获取原始颜色用于命名
            original_color = None
            for ann in annotations_data:
                if ann.get('color'):
                    c = ann['color'].lstrip('#').upper()
                    if len(c) == 3:
                        c = ''.join([x*2 for x in c])
                    if c == color_key:
                        original_color = ann.get('color', f'#{color_key}')
                        break
            
            # 使用颜色和标注类型命名
            color_name = original_color.replace('#', '') if original_color else color_key
            # 尝试获取对应的标注类型作为类别名（取第一个匹配的）
            category_name = 'unknown'
            for ann in annotations_data:
                if ann.get('color'):
                    c = ann['color'].lstrip('#').upper()
                    if len(c) == 3:
                        c = ''.join([x*2 for x in c])
                    if c == color_key:
                        category_name = ann.get('annotation_type', 'unknown')
                        break
            
            # 清理文件名中的特殊字符
            safe_color = color_name.replace('/', '_').replace('\\', '_')
            safe_category = category_name.replace('/', '_').replace('\\', '_')
            
            output_path = os.path.join(
                output_dir, 
                f"{base_name}_mask_{safe_category}_{safe_color}.png"
            )
            cv2.imwrite(output_path, mask)
            saved_files.append(output_path)
        
        return saved_files

