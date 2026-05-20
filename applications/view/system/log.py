import csv
import datetime
import io
from urllib.parse import quote

from flask import Blueprint, request, render_template, make_response
from sqlalchemy import desc
from applications.common.utils.http import table_api
from applications.common.utils.rights import authorize
from applications.models import AdminLog
from applications.schemas import LogOutSchema
from applications.common.curd import model_to_dicts

bp = Blueprint('log', __name__, url_prefix='/log')


# 日志管理
@bp.get('/')
@authorize("system:log:main")
def index():
    return render_template('system/admin_log/main.html')


# 登录日志
@bp.get('/loginLog')
@authorize("system:log:main")
def login_log():
    # orm查询
    # 使用分页获取data需要.items
    log = AdminLog.query.filter_by(
        url='/system/passport/login'
    ).order_by(desc(AdminLog.create_time)).layui_paginate()
    count = log.total
    return table_api(data=model_to_dicts(schema=LogOutSchema, data=log.items), count=count)


def _protect_csv_cell(value):
    if value is None:
        return ''
    text = str(value)
    if text == '':
        return ''
    first_char = text.lstrip(' ')[:1]
    if first_char in ('=', '+', '-', '@'):
        return "'" + text
    return text


def _generate_log_csv(logs):
    headers = ['编号', '请求方式', '接口', '浏览器', '操作地址', '访问时间', '操作人ID', '描述', '访问状态']
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_NONNUMERIC, lineterminator='\n')
    writer.writerow(headers)
    for log in logs:
        row = [
            log.id,
            log.method,
            log.url,
            log.user_agent,
            log.ip,
            log.create_time.strftime('%Y-%m-%d %H:%M:%S') if log.create_time else '',
            log.uid,
            log.desc,
            '成功' if log.success else '失败'
        ]
        writer.writerow([_protect_csv_cell(cell) for cell in row])
    return '\ufeff' + buffer.getvalue()


def _make_csv_response(csv_content, filename_prefix):
    timestamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    filename = f'{filename_prefix}_{timestamp}.csv'
    response = make_response(csv_content)
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(filename)}"
    return response


@bp.get('/operateLog/exportCsv')
@authorize("system:log:main")
def export_operate_log_csv():
    logs = AdminLog.query.filter(
        AdminLog.url != '/system/passport/login'
    ).order_by(desc(AdminLog.create_time)).all()
    csv_content = _generate_log_csv(logs)
    return _make_csv_response(csv_content, 'operate_log')


@bp.get('/loginLog/exportCsv')
@authorize("system:log:main")
def export_login_log_csv():
    logs = AdminLog.query.filter_by(
        url='/system/passport/login'
    ).order_by(desc(AdminLog.create_time)).all()
    csv_content = _generate_log_csv(logs)
    return _make_csv_response(csv_content, 'login_log')


# 操作日志
@bp.get('/operateLog')
@authorize("system:log:main")
def operate_log():
    # orm查询
    # 使用分页获取data需要.items
    log = AdminLog.query.filter(
        AdminLog.url != '/system/passport/login'
    ).order_by(
        desc(AdminLog.create_time)).layui_paginate()
    count = log.total
    return table_api(data=model_to_dicts(schema=LogOutSchema, data=log.items), count=count)
