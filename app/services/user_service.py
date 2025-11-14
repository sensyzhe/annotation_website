"""用户相关业务逻辑服务"""
from app import db
from app.models import User


def check_username_exists(username):
    """检查用户名是否已存在"""
    return User.query.filter_by(username=username).first() is not None


def create_user(username, password, role='user'):
    """创建新用户"""
    if check_username_exists(username):
        return None, '用户名已存在'
    
    user = User(username=username, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user, None


def get_user_by_username(username):
    """根据用户名获取用户"""
    return User.query.filter_by(username=username).first()


def get_user_by_id(user_id):
    """根据ID获取用户"""
    return User.query.get(user_id)


def update_user_role(user, new_role, current_user):
    """更新用户角色"""
    if user.id == current_user.id:
        return False, '不能修改自己的角色'
    
    if new_role not in ['uploader', 'annotator', 'reviewer', 'admin']:
        return False, '无效的角色'
    
    user.role = new_role
    db.session.commit()
    return True, '角色更新成功'


def delete_user(user, current_user):
    """删除用户"""
    if user.id == current_user.id:
        return False, '不能删除自己的账号'
    
    try:
        db.session.delete(user)
        db.session.commit()
        return True, '用户删除成功'
    except Exception as e:
        db.session.rollback()
        return False, f'删除失败: {str(e)}'


def batch_delete_users(user_ids, current_user):
    """批量删除用户"""
    if current_user.id in user_ids:
        return False, '不能删除自己的账号', 0, []
    
    deleted_count = 0
    errors = []
    
    try:
        for user_id in user_ids:
            user = User.query.get(user_id)
            if user:
                db.session.delete(user)
                deleted_count += 1
            else:
                errors.append(f'用户 #{user_id} 不存在')
        
        db.session.commit()
        message = f'成功删除 {deleted_count} 个用户'
        if errors:
            message += f'，{len(errors)} 个失败'
        return True, message, deleted_count, errors
    except Exception as e:
        db.session.rollback()
        return False, f'批量删除失败: {str(e)}', deleted_count, errors


def change_user_password(user, current_password, new_password):
    """修改用户密码"""
    if not current_password or not new_password:
        return False, '请填写所有字段'
    
    if not user.check_password(current_password):
        return False, '当前密码错误'
    
    user.set_password(new_password)
    db.session.commit()
    return True, '密码修改成功'

