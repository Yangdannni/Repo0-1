from flask_marshmallow.sqla import SQLAlchemyAutoSchema

from applications.extensions import ma
from marshmallow import fields

from applications.models import Power


class PowerSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = Power  # table = models.Album.__table__
        # include_relationships = True  # 输出模型对象时同时对外键，是否也一并进行处理
        include_fk = True  # 序列化阶段是否也一并返回主键
        # fields= ["id","name"] # 启动的字段列表
        # exclude = ["id","name"] # 排除字段列表

# 权限models序列化类
class PowerOutSchema(ma.Schema):
    id = fields.Integer()
    title = fields.Str(attribute="name")
    type = fields.Str()
    code = fields.Str()
    href = fields.Str(attribute="url")
    openType = fields.Str(attribute="open_type")
    parent_id = fields.Integer()
    icon = fields.Str()
    sort = fields.Integer()
    create_time = fields.DateTime()
    update_time = fields.DateTime()
    enable = fields.Integer()


class PowerOutSchema2(ma.Schema):  # 序列化类
    powerId = fields.Str(attribute="id")
    powerName = fields.Str(attribute="name")
    powerType = fields.Str(attribute="type")
    powerUrl = fields.Str(attribute="url")
    openType = fields.Str(attribute="open_type")
    parentId = fields.Str(attribute="parent_id")
    icon = fields.Str()
    sort = fields.Integer()
    create_time = fields.DateTime()
    update_time = fields.DateTime()
    enable = fields.Integer()


def _normalize_id(val):
    if val is None or val == '':
        return 0
    try:
        return int(val)
    except (TypeError, ValueError):
        return val


def _normalize_sort(val):
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def build_permission_tree(items, id_field='id', parent_id_field='parent_id',
                          sort_field='sort', children_field='children'):
    """将平级权限/菜单列表构建为树形结构，统一父子挂载和排序规则。"""
    nodes = [dict(it) for it in items]
    node_map = {}

    for node in nodes:
        node[children_field] = []
        node_map[_normalize_id(node.get(id_field))] = node

    roots = []
    for node in nodes:
        pid = _normalize_id(node.get(parent_id_field))
        if pid == 0 or pid not in node_map:
            roots.append(node)
        else:
            node_map[pid][children_field].append(node)

    def _sort(ns):
        ns.sort(key=lambda n: (_normalize_sort(n.get(sort_field)),
                               _normalize_id(n.get(id_field))))
        for n in ns:
            if n[children_field]:
                _sort(n[children_field])

    _sort(roots)
    return roots
