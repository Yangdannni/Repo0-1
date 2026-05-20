from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required

from applications.common.curd import model_to_dicts, enable_status, disable_status, get_one_by_id
from applications.common.utils.http import table_api, success_api, fail_api
from applications.common.utils.rights import authorize
from applications.common.utils.validate import str_escape
from applications.extensions import db
from applications.extensions.init_limit import limiter
from applications.models import Role, Power, User
from applications.schemas import RoleOutSchema, PowerOutSchema2
from applications.schemas.admin_power import flatten_power_tree_items

bp = Blueprint('role', __name__, url_prefix='/role')


@bp.get('/')
@authorize("system:role:main")
def main():
    return render_template('system/role/main.html')


@bp.get('/data')
@limiter.limit("60 per minute")
@authorize("system:role:main")
def table():
    role_name = str_escape(request.args.get('roleName', type=str))
    role_code = str_escape(request.args.get('roleCode', type=str))
    filters = []
    if role_name:
        filters.append(Role.name.contains(role_name))
    if role_code:
        filters.append(Role.code.contains(role_code))
    roles = Role.query.filter(*filters).layui_paginate()
    return table_api(data=RoleOutSchema(many=True).dump(roles), count=roles.total)


@bp.get('/add')
@authorize("system:role:add", log=True)
def add():
    return render_template('system/role/add.html')


@bp.post('/save')
@authorize("system:role:add", log=True)
def save():
    req = request.get_json(force=True)

    data = {
        "details": str_escape(req.get("details")),
        "enable": str_escape(req.get("enable")),
        "code": str_escape(req.get("roleCode")),
        "name": str_escape(req.get("roleName")),
        "sort": str_escape(req.get("sort"))
    }

    details = data.get('details')
    del data['details']

    if not all(data.values()):
        return fail_api(msg="参数不足")

    data['details'] = details

    if not data['sort'].isdigit():
        return fail_api(msg="参数 sort 需为整数")

    role = Role(**data)
    db.session.add(role)
    db.session.commit()
    return success_api(msg="添加角色成功")


@bp.get('/power/<int:_id>')
@authorize("system:role:power", log=True)
def power(_id):
    return render_template('system/role/power.html', id=_id)


@bp.get('/getRolePower/<int:id>')
@authorize("system:role:main", log=True)
def get_role_power(id):
    role = Role.query.filter_by(id=id).first()
    check_power_ids = [power.id for power in role.power]
    powers = Power.query.all()
    output = PowerOutSchema2(many=True).dump(powers)
    for item in output:
        if int(item.get("powerId")) in check_power_ids:
            item["checkArr"] = "1"
        else:
            item["checkArr"] = "0"
    output = flatten_power_tree_items(
        output,
        id_field='powerId',
        parent_id_field='parentId',
        sort_field='sort',
        children_field='children',
    )
    return jsonify({
        "data": output,
        "status": {"code": 200, "message": "默认"}
    })


@bp.put('/saveRolePower')
@authorize("system:role:edit", log=True)
def save_role_power():
    req_form = request.form
    power_ids = req_form.get("powerIds")
    power_list = power_ids.split(',')
    role_id = req_form.get("roleId")
    role = Role.query.filter_by(id=role_id).first()

    if not role:
        return fail_api(msg="角色不存在")

    powers = Power.query.filter(Power.id.in_(power_list)).all()
    role.power = powers

    db.session.commit()
    return success_api(msg="授权成功")


@bp.get('/edit/<int:id>')
@authorize("system:role:edit", log=True)
def edit(id):
    r = get_one_by_id(model=Role, id=id)
    return render_template('system/role/edit.html', role=r)


@bp.put('/update')
@authorize("system:role:edit", log=True)
def update():
    req_json = request.get_json(force=True)
    id = req_json.get("roleId")

    data = {
        "code": str_escape(req_json.get("roleCode")),
        "name": str_escape(req_json.get("roleName")),
        "sort": str_escape(req_json.get("sort")),
        "enable": str_escape(req_json.get("enable")),
        "details": str_escape(req_json.get("details"))
    }

    if not data['enable'].isdigit():
        return fail_api(msg="参数 enable 需为整数")

    if not data['sort'].isdigit():
        return fail_api(msg="参数 sort 需为整数")

    role = Role.query.filter_by(id=id).update(data)
    db.session.commit()
    if not role:
        return fail_api(msg="更新角色失败")

    return success_api(msg="更新角色成功")


@bp.put('/enable')
@authorize("system:role:edit", log=True)
def enable():
    _id = request.get_json(force=True).get('roleId')
    if _id:
        res = enable_status(Role, _id)
        if not res:
            return fail_api(msg="出错啦")
        return success_api(msg="启动成功")
    return fail_api(msg="数据错误")


@bp.put('/disable')
@authorize("system:role:edit", log=True)
def dis_enable():
    _id = request.get_json(force=True).get('roleId')
    if _id:
        res = disable_status(Role, _id)
        if not res:
            return fail_api(msg="出错啦")
        return success_api(msg="禁用成功")
    return fail_api(msg="数据错误")


@bp.delete('/remove/<int:id>')
@authorize("system:role:remove", log=True)
def remove(id):
    role = Role.query.filter_by(id=id).first()

    if not role:
        return fail_api(msg="角色不存在")

    role.power = []
    role.user = []

    r = Role.query.filter_by(id=id).delete()
    db.session.commit()
    if not r:
        return fail_api(msg="角色删除失败")
    return success_api(msg="角色删除成功")
