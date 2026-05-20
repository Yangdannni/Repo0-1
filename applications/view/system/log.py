from flask import Blueprint, request, render_template, make_response
from sqlalchemy import desc
from applications.common.utils.http import table_api
from applications.common.utils.rights import authorize
from applications.models import AdminLog
from applications.schemas import LogOutSchema
from applications.common.curd import model_to_dicts
import csv
import io
import datetime

bp = Blueprint('log', __name__, url_prefix='/log')


def escape_csv_value(value):
    """
    处理 CSV 特殊字符和公式注入风险
    """
    if value is None:
        return ''
    value_str = str(value)
    # 防止 CSV Formula Injection
    if value_str.startswith(('=', '+', '-', '@', '\t', '\r', '\n')):
        value_str = "'" + value_str
    return value_str


def generate_csv(headers, rows):
    """
    生成 CSV 文件内容
    """
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')
    
    # 写入表头
    writer.writerow(headers)
    
    # 写入数据行
    for row in rows:
        writer.writerow([escape_csv_value(cell) for cell in row])
    
    return output.getvalue()


def build_log_query(is_login_log=False):
    """
    构建日志查询对象（与列表接口一致的逻辑）
    """
    query = AdminLog.query
    if is_login_log:
        query = query.filter_by(url='/system/passport/login')
    else:
        query = query.filter(AdminLog.url != '/system/passport/login')
    return query.order_by(desc(AdminLog.create_time))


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


# 导出登录日志 CSV
@bp.get('/exportLoginLog')
@authorize("system:log:main")
def export_login_log():
    # 获取全部数据（不分页）
    logs = build_log_query(is_login_log=True).all()
    
    # 构建 CSV 数据
    headers = ['编号', '请求方式', '接口', '浏览器', '操作地址', '访问时间', '操作人ID', '描述', '访问状态']
    rows = []
    for log in logs:
        rows.append([
            log.id,
            log.method,
            log.url,
            log.user_agent,
            log.ip,
            log.create_time.strftime('%Y-%m-%d %H:%M:%S') if log.create_time else '',
            log.uid,
            log.desc,
            '成功' if log.success == 1 else '失败'
        ])
    
    # 生成 CSV
    csv_content = generate_csv(headers, rows)
    
    # 生成文件名
    filename = f"登录日志_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
    
    # 构建响应
    response = make_response(csv_content)
    response.headers['Content-Type'] = 'text/csv; charset=utf-8-sig'
    response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    return response


# 导出操作日志 CSV
@bp.get('/exportOperateLog')
@authorize("system:log:main")
def export_operate_log():
    # 获取全部数据（不分页）
    logs = build_log_query(is_login_log=False).all()
    
    # 构建 CSV 数据
    headers = ['编号', '请求方式', '接口', '浏览器', '操作地址', '访问时间', '操作人ID', '描述', '访问状态']
    rows = []
    for log in logs:
        rows.append([
            log.id,
            log.method,
            log.url,
            log.user_agent,
            log.ip,
            log.create_time.strftime('%Y-%m-%d %H:%M:%S') if log.create_time else '',
            log.uid,
            log.desc,
            '成功' if log.success == 1 else '失败'
        ])
    
    # 生成 CSV
    csv_content = generate_csv(headers, rows)
    
    # 生成文件名
    filename = f"操作日志_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
    
    # 构建响应
    response = make_response(csv_content)
    response.headers['Content-Type'] = 'text/csv; charset=utf-8-sig'
    response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    return response
