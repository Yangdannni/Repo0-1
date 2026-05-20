from flask import Blueprint, render_template, session
from flask_login import login_required, current_user

bp = Blueprint('index', __name__, url_prefix='/')


# 首页
@bp.get('/')
@login_required
def index():
    user = current_user
    permission_refresh_notice = session.pop('permission_refresh_notice', '')
    return render_template('system/index.html', user=user, permission_refresh_notice=permission_refresh_notice)


