"""权限检查工具函数"""
from functools import wraps
from flask import jsonify, redirect, url_for, flash, request
from flask_login import current_user


def require_annotator():
    """检查用户是否有标注权限"""
    if not current_user.is_authenticated:
        return False
    return current_user.role in ['annotator', 'admin', 'reviewer']


def require_reviewer():
    """检查用户是否有审核权限"""
    if not current_user.is_authenticated:
        return False
    return current_user.role in ['reviewer', 'admin']


def annotator_required(f):
    """装饰器：要求用户有标注权限"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not require_annotator():
            if request.is_json:
                return jsonify({'success': False, 'message': '仅标注人或管理员可执行此操作'}), 403
            flash('仅标注人或管理员可执行此操作', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


def reviewer_required(f):
    """装饰器：要求用户有审核权限"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not require_reviewer():
            if request.is_json:
                return jsonify({'success': False, 'message': '仅审核人或管理员可执行此操作'}), 403
            flash('仅审核人或管理员可执行此操作', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


def require_uploader():
    """检查用户是否有上传权限"""
    if not current_user.is_authenticated:
        return False
    return current_user.role in ['uploader', 'admin']

