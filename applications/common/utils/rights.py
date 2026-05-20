from functools import wraps
from flask import abort, request, jsonify, session, current_app
from flask_login import login_required, current_user
from applications.common.admin import admin_log


def is_role_changed(user):
    """检查用户的角色是否发生了权限变更"""
    if user.username == current_app.config.get("SUPERADMIN"):
        return False, None, None

    old_role_times = session.get('role_update_times', {})
    if not old_role_times:
        return False, None, None

    for role in user.role:
        if role.enable == 0:
            continue

        old_time = old_role_times.get(role.id)
        current_time = role.update_time.timestamp() if role.update_time else 0

        if old_time is None or current_time > old_time:
            return True, role.id, role.name

    return False, None, None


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
            # 定义管理员的id为1
            if current_user.username == current_app.config.get("SUPERADMIN"):

                if log:
                    admin_log(request=request, is_access=True)

                return func(*args, **kwargs)

            # 检查角色权限是否变更
            changed, role_id, role_name = is_role_changed(current_user)
            if changed:
                if request.method == 'GET':
                    abort(403)
                else:
                    return jsonify(success=False, msg=f"您的角色「{role_name}」权限已变更，请重新登录！")

            if not power in session.get('permissions'):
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
