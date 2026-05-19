from functools import wraps
from flask import abort, request, jsonify, session, current_app
from flask_login import login_required, current_user
from applications.common.admin import admin_log


def get_user_powers(user=None):
    """
    获取用户的所有权限对象
    """
    if user is None:
        user = current_user
    
    if not getattr(user, 'is_authenticated', False):
        return []
    
    # 检查用户是否被禁用
    if getattr(user, 'enable', 0) != 1:
        return []
    
    if user.username == current_app.config.get("SUPERADMIN"):
        from applications.models import Power
        return Power.query.filter(Power.enable == 1).all()
    
    powers = []
    for role in user.role:
        if role.enable == 1:
            for power in role.power:
                if power.enable == 1 and power not in powers:
                    powers.append(power)
    return powers


def get_user_power_codes(user=None):
    """
    获取用户的所有权限标识列表
    """
    powers = get_user_powers(user)
    return [p.code for p in powers]


def authorize(power: str, log: bool = False):
    """
    用户权限判断，用于判断目前会话用户是否拥有访问权限。
    在模板中有与之对应的全局非修饰函数 authorize ，此函数定义位于 `applications/extensions/init_template_directives.py` 。

    :param power: 权限标识
    :type power: str
    :param log: 是否记录日志, defaults to False
    :type log: bool, optional
    """
    def decorator(func):
        @login_required
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 检查用户是否被禁用
            if getattr(current_user, 'enable', 0) != 1:
                if log:
                    admin_log(request=request, is_access=False)
                if request.method == 'GET':
                    abort(403)
                else:
                    return jsonify(success=False, msg="用户已被禁用或不存在!")
            
            # 定义管理员的id为1
            if current_user.username == current_app.config.get("SUPERADMIN"):

                if log:
                    admin_log(request=request, is_access=True)

                return func(*args, **kwargs)
            
            # 使用统一权限函数
            power_codes = get_user_power_codes()
            if not power in power_codes:
                if log:
                    admin_log(request=request, is_access=False)
                if request.method == 'GET':
                    abort(403)
                else:
                    return jsonify(success=False, msg="权限不足!")

            if log:
                admin_log(request=request, is_access=True)

            return func(*args, **kwargs)

        return wrapper

    return decorator
