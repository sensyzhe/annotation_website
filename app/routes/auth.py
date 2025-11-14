"""认证相关路由"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app import db, login_manager
from app.models import User

auth_bp = Blueprint('auth', __name__, url_prefix='')

# 注意：load_user 应该在 routes/routes.py 中定义，避免重复定义


@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        # 审核人直接跳转到审核工作台
        if current_user.role == 'reviewer':
            return redirect(url_for('main.review_dashboard'))
        return render_template('index.html')
    return redirect(url_for('main.login'))


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
                return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role', 'user')
        
        if not all([username, password, confirm_password]):
            flash('所有字段都必须填写', 'danger')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('两次密码输入不一致', 'danger')
            return render_template('register.html')
        
        from app.services.user_service import create_user
        
        # 角色校验
        allowed_roles = {'uploader', 'annotator', 'reviewer', 'admin', 'user'}
        if role not in allowed_roles:
            role = 'user'
        
        user, error = create_user(username, password, role)
        if error:
            flash(error, 'danger')
            return render_template('register.html')
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('main.login'))
    
    return render_template('register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        # 根据用户角色跳转到不同页面
        if current_user.role == 'reviewer':
            return redirect(url_for('main.review_dashboard'))
        else:
            return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        from app.services.user_service import get_user_by_username
        user = get_user_by_username(username)
        
        if user and user.check_password(password):
            login_user(user)
            flash('登录成功！', 'success')
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            # 根据用户角色跳转到不同页面
            elif user.role == 'reviewer':
                return redirect(url_for('main.review_dashboard'))
            else:
                return redirect(url_for('main.index'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    try:
        logout_user()
        # 清理session，确保完全退出
        from flask import session
        session.clear()
        flash('已退出登录', 'info')
        return redirect(url_for('main.login'))
    except Exception as e:
        print(f"[登出] 登出失败: {e}")
        import traceback
        print(f"[登出] 错误堆栈:\n{traceback.format_exc()}")
        # 即使出错也尝试重定向到登录页
        from flask import session
        session.clear()
        return redirect(url_for('main.login'))


@auth_bp.route('/account/settings')
@login_required
def account_settings():
    return render_template('account_settings.html')


@auth_bp.route('/account/change_password', methods=['POST'])
@login_required
def change_password():
    data = request.get_json()
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if not current_password or not new_password:
        return jsonify({'success': False, 'message': '请填写所有字段'}), 400
    
    # 验证当前密码
    if not current_user.check_password(current_password):
        return jsonify({'success': False, 'message': '当前密码错误'}), 400
    
    from app.services.user_service import change_user_password
    success, message = change_user_password(current_user, current_password, new_password)
    
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 400


@auth_bp.route('/account/delete', methods=['POST'])
@login_required
def delete_account():
    # 不允许管理员自行注销
    if current_user.is_admin():
        return jsonify({'success': False, 'message': '管理员账号不能自行注销'}), 403
    
    user_id = current_user.id
    
    try:
        # 退出登录
        logout_user()
        
        # 删除用户
        from app.services.user_service import get_user_by_id, delete_user
        user = get_user_by_id(user_id)
        if user:
            success, message = delete_user(user, current_user)
            if not success:
                return jsonify({'success': False, 'message': message}), 500
        
        return jsonify({'success': True, 'message': '账号已注销'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'注销失败: {str(e)}'}), 500

