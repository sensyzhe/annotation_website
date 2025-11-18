"""
从标注数据生成Mask图的工具脚本

使用方法：
1. 从数据库导出标注数据
2. 运行此脚本生成mask图

数据格式说明：
- points字段存储的是相对坐标（0-1之间）：[{"x": 0.1, "y": 0.2}, ...]
- drawMode字段：'polygon'（多边形）或 'freehand'（曲线）
"""

import json
import numpy as np
import cv2
from PIL import Image
import os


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
            - annotation_type: 标注类型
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
    
    draw_mode = annotation.get('drawMode', 'polygon')
    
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


def generate_masks_for_image(image_path, annotations_data, output_dir):
    """
    为一张图片的所有标注生成mask
    
    参数:
        image_path: 原始图片路径
        annotations_data: 标注数据列表
        output_dir: 输出目录
    """
    # 读取图片获取尺寸
    img = cv2.imread(image_path)
    if img is None:
        print(f"无法读取图片: {image_path}")
        return
    
    height, width = img.shape[:2]
    
    # 为每个标注类型生成单独的mask
    masks_by_type = {}
    
    for ann in annotations_data:
        ann_type = ann.get('annotation_type', 'unknown')
        
        if ann_type not in masks_by_type:
            masks_by_type[ann_type] = np.zeros((height, width), dtype=np.uint8)
        
        mask = generate_mask_from_annotation(ann, width, height)
        if mask is not None:
            # 合并到对应类型的mask中
            masks_by_type[ann_type] = cv2.bitwise_or(
                masks_by_type[ann_type], 
                mask
            )
    
    # 保存mask
    image_name = os.path.basename(image_path)
    base_name = os.path.splitext(image_name)[0]
    
    for ann_type, mask in masks_by_type.items():
        output_path = os.path.join(
            output_dir, 
            f"{base_name}_{ann_type}_mask.png"
        )
        cv2.imwrite(output_path, mask)
        print(f"已保存: {output_path}")
    
    # 也可以生成一个合并的mask（所有类型）
    if masks_by_type:
        combined_mask = np.zeros((height, width), dtype=np.uint8)
        for mask in masks_by_type.values():
            combined_mask = cv2.bitwise_or(combined_mask, mask)
        
        output_path = os.path.join(output_dir, f"{base_name}_combined_mask.png")
        cv2.imwrite(output_path, combined_mask)
        print(f"已保存合并mask: {output_path}")


def load_annotations_from_json(json_path):
    """从JSON文件加载标注数据"""
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def export_annotations_from_database():
    """
    从数据库导出标注数据的示例代码
    需要根据你的数据库配置修改
    """
    # 示例：使用SQLAlchemy导出
    """
    from app import db, create_app
    from app.models import Annotation, OralImage
    
    app = create_app()
    with app.app_context():
        annotations = Annotation.query.all()
        
        annotations_data = []
        for ann in annotations:
            ann_data = {
                'id': ann.id,
                'oral_image_id': ann.oral_image_id,
                'annotation_type': ann.annotation_type,
                'tooth_position': ann.tooth_position,
                'points': json.loads(ann.points) if ann.points else None,
                'color': ann.color,
                'attributes': json.loads(ann.attributes) if ann.attributes else {},
                'notes': ann.notes,
                'drawMode': json.loads(ann.attributes).get('drawMode') if ann.attributes else 'polygon'
            }
            annotations_data.append(ann_data)
        
        # 保存为JSON
        with open('annotations_export.json', 'w', encoding='utf-8') as f:
            json.dump(annotations_data, f, ensure_ascii=False, indent=2)
    """
    pass


if __name__ == '__main__':
    # 使用示例
    
    # 1. 准备标注数据（从数据库导出或手动创建）
    # 标注数据格式示例
    sample_annotation = {
        'annotation_type': 'tooth_position',
        'points': [
            {'x': 0.2, 'y': 0.3},
            {'x': 0.4, 'y': 0.3},
            {'x': 0.4, 'y': 0.5},
            {'x': 0.2, 'y': 0.5}
        ],
        'drawMode': 'polygon'  # 或 'freehand'
    }
    
    # 2. 生成mask
    image_path = 'path/to/your/image.jpg'
    annotations = [sample_annotation]
    output_dir = 'output_masks'
    
    os.makedirs(output_dir, exist_ok=True)
    generate_masks_for_image(image_path, annotations, output_dir)
    
    print("Mask生成完成！")

