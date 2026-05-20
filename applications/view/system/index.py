from flask import Blueprint, render_template, session
from flask_login import login_required, current_user
from applications.common.utils.rights import PERMISSION_REFRESH_NOTICE_KEY

bp = Blueprint('index', __name__, url_prefix='/')


# 首页
@bp.get('/')
@login_required
def index():
    user = current_user
    permission_refresh_notice = session.pop(PERMISSION_REFRESH_NOTICE_KEY, None)
    return render_template('system/index.html', user=user, permission_refresh_notice=permission_refresh_notice)


