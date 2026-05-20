from functools import wraps
from flask import abort, request, jsonify, session, current_app, make_response, url_for
from flask_login import login_required, current_user
from applications.common.admin import admin_log


PERMISSION_REFRESH_HEADER = 'X-Permission-Refresh'
ROLE_VERSION_SESSION_KEY = 'role_permission_versions'
PERMISSION_REFRESH_NOTICE_KEY = 'permission_refresh_notice'


def _get_user_roles(user):
    role_query = user.role
    if hasattr(role_query, 'all'):
        return role_query.all()
    return list(role_query)


def _build_permissions(user):
    permissions = []
    seen = set()
    for role in _get_user_roles(user):
        if role.enable == 0:
            continue
        for p in role.power:
            if p.enable == 0 or p.code in seen:
                continue
            seen.add(p.code)
            permissions.append(p.code)
    return permissions


def _build_role_versions(user):
    versions = {}
    for role in _get_user_roles(user):
        versions[str(role.id)] = role.update_time.isoformat() if role.update_time else ''
    return versions


def refresh_user_session_permissions(user):
    session['permissions'] = _build_permissions(user)
    session[ROLE_VERSION_SESSION_KEY] = _build_role_versions(user)


def _check_role_changed(user):
    if user.username == current_app.config.get("SUPERADMIN"):
        return False, None

    current_versions = _build_role_versions(user)
    session_versions = session.get(ROLE_VERSION_SESSION_KEY)

    if session_versions is None:
        refresh_user_session_permissions(user)
        return False, None

    if current_versions != session_versions:
        refresh_user_session_permissions(user)
        message = '您的角色权限已更新，请刷新页面或重新登录后重试'
        session[PERMISSION_REFRESH_NOTICE_KEY] = message
        return True, message

    return False, None


def _make_refresh_response():
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        response = make_response('', 403)
        response.headers[PERMISSION_REFRESH_HEADER] = '1'
        return response
    return make_response(
        '<script>window.top.location.href="%s";</script>' % url_for('index.index'),
        403
    )


def authorize(power: str, log: bool = False):
    def decorator(func):
        @login_required
        @wraps(func)
        def wrapper(*args, **kwargs):
            if current_user.username == current_app.config.get("SUPERADMIN"):
                if log:
                    admin_log(request=request, is_access=True)
                return func(*args, **kwargs)

            changed, _ = _check_role_changed(current_user)
            if changed:
                if log:
                    admin_log(request=request, is_access=False)
                return _make_refresh_response()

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
