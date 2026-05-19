from functools import wraps
from flask import abort, request, jsonify, current_app
from flask_login import login_required, current_user
from applications.common.admin import admin_log
from applications.models import Power


def get_user_powers(user=None):
    if user is None:
        user = current_user

    if not getattr(user, 'is_authenticated', False):
        return []

    if getattr(user, 'username', None) == current_app.config.get("SUPERADMIN"):
        return Power.query.filter(Power.enable == 1).all()

    powers = []
    power_ids = set()
    for role in user.role:
        if role.enable == 0:
            continue
        for power in role.power:
            if power.enable == 0 or power.id in power_ids:
                continue
            power_ids.add(power.id)
            powers.append(power)
    return powers


def get_user_power_codes(user=None):
    return [power.code for power in get_user_powers(user)]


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
            if getattr(current_user, 'username', None) == current_app.config.get("SUPERADMIN"):
                if log:
                    admin_log(request=request, is_access=True)
                return func(*args, **kwargs)

            user_power_codes = get_user_power_codes(current_user)
            if power not in user_power_codes:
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
