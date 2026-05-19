from flask import current_app
from flask_login import current_user
from flask_wtf.csrf import generate_csrf
from applications.common.utils.rights import get_user_power_codes


def init_template_directives(app):
    @app.template_global()
    def authorize(power):
        # 检查用户是否被禁用
        if getattr(current_user, 'enable', 0) != 1:
            return False
        
        if current_user.username != current_app.config.get("SUPERADMIN"):
            return bool(power in get_user_power_codes())
        else:
            return True

    @app.template_global()
    def csrf_input():
        return f'<input type="hidden" name="csrf_token" value="{generate_csrf()}">'

