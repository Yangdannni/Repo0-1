from flask import jsonify, current_app, Blueprint, render_template
from flask_login import login_required, current_user

from ...models import Power
from ...schemas import PowerOutSchema
from ...schemas.admin_power import build_power_tree_items

bp = Blueprint('rights', __name__, url_prefix='/rights')


@bp.get('/configs')
@login_required
def configs():
    config = dict(logo={
        "title": current_app.config.get("SYSTEM_NAME"),
        "image": "/static/system/admin/images/logo.png"
    }, menu={
        "data": "/system/rights/menu",
        "collaspe": False,
        "accordion": True,
        "method": "GET",
        "control": False,
        "controlWidth": 500,
        "select": "0",
        "async": True
    }, tab={
        "enable": True,
        "keepState": True,
        "session": True,
        "preload": False,
        "max": 30,
        "index": {
            "id": "10",
            "href": "/system/rights/welcome",
            "title": "首页"
        }
    }, theme={
        "defaultColor": "2",
        "defaultMenu": "dark-theme",
        "allowCustom": True
    }, colors=[{
        "id": "1",
        "color": "#2d8cf0"
    }, {
        "id": "2",
        "color": "#5FB878"
    }, {
        "id": "3",
        "color": "#1E9FFF"
    }, {
        "id": "4",
        "color": "#FFB800"
    }, {
        "id": "5",
        "color": "darkgray"
    }], links=current_app.config.get("SYSTEM_PANEL_LINKS"), other={
        "keepLoad": 0,
        "autoHead": False
    }, header={
        'message': '/system/rights/message'
    })
    return jsonify(config)


@bp.get('/message')
@login_required
def message():
    return dict(code=200,
                data=[
                    {
                        "id": 1,
                        "title": "通知",
                        "children": [
                            {
                                "id": 11,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/ThXAXghbEsBCCSDihZxY.png",
                                "title": "你收到了 14 份新周报",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 12,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/OKJXDXrmkNshAMvwtvhu.png",
                                "title": "曲妮妮 已通过第三轮面试",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 11,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/kISTdvpyTAhtGxpovNWd.png",
                                "title": "可以区分多种通知类型",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 12,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/GvqBnKhFgObvnSGkDsje.png",
                                "title": "左侧图标用于区分不同的类型",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 11,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/ThXAXghbEsBCCSDihZxY.png",
                                "title": "内容不要超过两行字",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            }
                        ]
                    },
                    {
                        "id": 2,
                        "title": "消息",
                        "children": [
                            {
                                "id": 11,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/ThXAXghbEsBCCSDihZxY.png",
                                "title": "你收到了 14 份新周报",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 12,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/OKJXDXrmkNshAMvwtvhu.png",
                                "title": "曲妮妮 已通过第三轮面试",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 11,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/kISTdvpyTAhtGxpovNWd.png",
                                "title": "可以区分多种通知类型",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 12,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/GvqBnKhFgObvnSGkDsje.png",
                                "title": "左侧图标用于区分不同的类型",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            },
                            {
                                "id": 11,
                                "avatar": "https://gw.alipayobjects.com/zos/rmsportal/ThXAXghbEsBCCSDihZxY.png",
                                "title": "内容不要超过两行字",
                                "context": "这是消息内容。",
                                "form": "就眠仪式",
                                "time": "刚刚"
                            }
                        ]
                    },
                    {
                        "id": 3,
                        "title": "代办",
                        "children": []
                    }
                ])


def _dump_menu_tree(powers):
    serialized_powers = PowerOutSchema(many=True).dump(powers)
    return build_power_tree_items(serialized_powers)


def _get_current_user_menu_powers():
    if current_user.username == current_app.config.get("SUPERADMIN"):
        return Power.query.filter(Power.enable == 1, Power.type.in_(['0', '1'])).all()

    powers = []
    for role in current_user.role:
        if role.enable == 0:
            continue
        for power in role.power:
            if power.enable == 0:
                continue
            if int(power.type) in [0, 1] and power not in powers:
                powers.append(power)
    return powers


@bp.get('/menu')
@login_required
def menu():
    return jsonify(_dump_menu_tree(_get_current_user_menu_powers()))


@bp.get('/welcome')
@login_required
def welcome():
    return render_template('system/analysis/main.html')
