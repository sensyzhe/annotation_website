"""数据验证工具函数"""
import os


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'bmp'}


def validate_annotation_data(data):
    """验证标注数据格式"""
    if not isinstance(data, dict):
        return False, "数据格式错误"
    
    annotations = data.get('annotations', [])
    if not isinstance(annotations, list):
        return False, "标注数据必须是列表"
    
    return True, None


def validate_facial_annotation_data(data):
    """验证面部标注数据格式"""
    if not isinstance(data, dict):
        return False, "数据格式错误"
    
    annotations_by_type = data.get('annotations_by_type', {})
    if not isinstance(annotations_by_type, dict):
        return False, "annotations_by_type必须是字典"
    
    return True, None

