from functools import wraps

from flask import abort, request, jsonify, current_app
from flask_login import login_required, current_user

from applications.common.admin import admin_log


def get_user_powers(user=None):
    if user is None:
        user = current_user
    if not getattr(user, 'is_authenticated', False):
        return []
    if getattr(user, 'enable', 0) != 1:
        return []
    if getattr(user, 'username', None) == current_app.config.get("SUPERADMIN"):
        from applications.models import Power
        return Power.query.filter(Power.enable == 1).all()

    powers = []
    for role in user.role:
        if role.enable != 1:
            continue
        for power in role.power:
            if power.enable == 1 and power not in powers:
                powers.append(power)
    return powers


def get_user_power_codes(user=None):
    return [power.code for power in get_user_powers(user)]


def authorize(power: str, log: bool = False):
    def decorator(func):
        @login_required
        @wraps(func)
        def wrapper(*args, **kwargs):
            if getattr(current_user, 'enable', 0) != 1:
                if log:
                    admin_log(request=request, is_access=False)
                if request.method == 'GET':
                    abort(403)
                return jsonify(success=False, msg="用户已被禁用或不存在!")

            if getattr(current_user, 'username', None) == current_app.config.get("SUPERADMIN"):
                if log:
                    admin_log(request=request, is_access=True)
                return func(*args, **kwargs)

            if power not in get_user_power_codes(current_user):
                if log:
                    admin_log(request=request, is_access=False)
                if request.method == 'GET':
                    abort(403)
                return jsonify(success=False, msg="权限不足!")

            if log:
                admin_log(request=request, is_access=True)
            return func(*args, **kwargs)

        return wrapper

    return decorator
