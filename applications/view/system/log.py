import csv
import datetime
import io
from urllib.parse import quote

from flask import Blueprint, render_template, make_response
from sqlalchemy import desc

from applications.common.curd import model_to_dicts
from applications.common.utils.http import table_api
from applications.common.utils.rights import authorize
from applications.models import AdminLog, User
from applications.schemas import LogOutSchema

bp = Blueprint('log', __name__, url_prefix='/log')


def build_login_log_query():
    return AdminLog.query.filter_by(url='/system/passport/login').order_by(desc(AdminLog.create_time))


def build_operate_log_query():
    return AdminLog.query.filter(AdminLog.url != '/system/passport/login').order_by(desc(AdminLog.create_time))


def protect_csv_cell(value):
    if value is None:
        return ''
    text = str(value)
    stripped = text.lstrip(' ')
    if text[:1] in ('\t', '\r', '\n') or stripped[:1] in ('=', '+', '-', '@'):
        return "'" + text
    return text


def build_operator_map(logs):
    user_ids = sorted({log.uid for log in logs if log.uid is not None})
    if not user_ids:
        return {}
    users = User.query.filter(User.id.in_(user_ids)).all()
    return {user.id: (user.realname or user.username or str(user.id)) for user in users}


def build_csv_content(headers, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')
    writer.writerow(headers)
    for row in rows:
        writer.writerow([protect_csv_cell(cell) for cell in row])
    return '\ufeff' + buffer.getvalue()


def make_csv_download_response(filename_prefix, headers, rows):
    timestamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    filename = f'{filename_prefix}_{timestamp}.csv'
    response = make_response(build_csv_content(headers, rows))
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(filename)}"
    return response


@bp.get('/')
@authorize('system:log:main')
def index():
    return render_template('system/admin_log/main.html')


@bp.get('/loginLog')
@authorize('system:log:main')
def login_log():
    log = build_login_log_query().layui_paginate()
    return table_api(data=model_to_dicts(schema=LogOutSchema, data=log.items), count=log.total)


@bp.get('/operateLog')
@authorize('system:log:main')
def operate_log():
    log = build_operate_log_query().layui_paginate()
    return table_api(data=model_to_dicts(schema=LogOutSchema, data=log.items), count=log.total)


@bp.get('/operateLog/exportCsv')
@authorize('system:log:main')
def export_operate_log_csv():
    logs = build_operate_log_query().all()
    operator_map = build_operator_map(logs)
    headers = ['编号', '操作人', '操作人ID', '请求方式', '请求路径', 'IP', '访问状态', '描述', '浏览器', '访问时间']
    rows = [
        [
            log.id,
            operator_map.get(log.uid, ''),
            log.uid,
            log.method,
            log.url,
            log.ip,
            '成功' if log.success else '失败',
            log.desc,
            log.user_agent,
            log.create_time.strftime('%Y-%m-%d %H:%M:%S') if log.create_time else ''
        ]
        for log in logs
    ]
    return make_csv_download_response('operate_log', headers, rows)
