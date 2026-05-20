from functools import wraps
from flask import abort, request, jsonify, session, current_app, make_response, url_for
from flask_login import login_required, current_user
from applications.common.admin import admin_log


PERMISSION_REFRESH_HEADER = 'X-Permission-Refresh'
PERMISSION_REFRESH_SESSION_KEY = 'permission_refresh_notice'
ROLE_VERSION_SESSION_KEY = 'role_permission_versions'


def get_user_roles(user):
    role_query = user.role
    if hasattr(role_query, 'all'):
        return role_query.all()
    return list(role_query)


def build_user_permissions(user):
    permissions = []
    seen_codes = set()
    for role in get_user_roles(user):
        if role.enable == 0:
            continue
        for power in role.power:
            if power.enable == 0 or power.code in seen_codes:
                continue
            seen_codes.add(power.code)
            permissions.append(power.code)
    return permissions


def build_role_permission_versions(user):
    versions = {}
    for role in get_user_roles(user):
        versions[str(role.id)] = role.update_time.isoformat() if role.update_time else ''
    return versions


def refresh_user_permission_session(user):
    session['permissions'] = build_user_permissions(user)
    session[ROLE_VERSION_SESSION_KEY] = build_role_permission_versions(user)


def get_permission_refresh_message():
    return '您的角色权限已更新，请刷新页面或重新登录后重试'


def check_permission_refresh(user):
    if user.username == current_app.config.get("SUPERADMIN"):
        return False, None
    current_versions = build_role_permission_versions(user)
    session_versions = session.get(ROLE_VERSION_SESSION_KEY)
    if session_versions is None:
        refresh_user_permission_session(user)
        return False, None
    if current_versions != session_versions:
        refresh_user_permission_session(user)
        message = get_permission_refresh_message()
        session[PERMISSION_REFRESH_SESSION_KEY] = message
        return True, message
    return False, None


def build_permission_refresh_response(_message):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        response = make_response('', 403)
        response.headers[PERMISSION_REFRESH_HEADER] = '1'
        return response
    html = '<script>window.top.location.href="%s";</script>' % url_for('index.index')
    return make_response(html, 403)


def authorize(power: str, log: bool = False):
    def decorator(func):
        @login_required
        @wraps(func)
        def wrapper(*args, **kwargs):
            if current_user.username == current_app.config.get("SUPERADMIN"):
                if log:
                    admin_log(request=request, is_access=True)
                return func(*args, **kwargs)

            changed, message = check_permission_refresh(current_user)
            if changed:
                if log:
                    admin_log(request=request, is_access=False)
                return build_permission_refresh_response(message)

            if power not in session.get('permissions', []):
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
