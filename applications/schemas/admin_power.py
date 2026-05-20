from flask_marshmallow.sqla import SQLAlchemyAutoSchema

from applications.extensions import ma
from marshmallow import fields

from applications.models import Power


class PowerSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = Power
        include_fk = True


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


class PowerOutSchema2(ma.Schema):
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


def _normalize_tree_value(value):
    if value in (None, '', 'None'):
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


def _normalize_sort_value(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def build_power_tree_items(items, id_field='id', parent_id_field='parent_id', sort_field='sort', children_field='children'):
    nodes = [dict(item) for item in items]
    node_map = {}

    for node in nodes:
        node[children_field] = []
        node_map[_normalize_tree_value(node.get(id_field))] = node

    root_nodes = []
    for node in nodes:
        parent_id = _normalize_tree_value(node.get(parent_id_field))
        if parent_id == 0 or parent_id not in node_map:
            root_nodes.append(node)
        else:
            node_map[parent_id][children_field].append(node)

    def sort_nodes(current_nodes):
        current_nodes.sort(key=lambda item: (_normalize_sort_value(item.get(sort_field)), _normalize_tree_value(item.get(id_field))))
        for current_node in current_nodes:
            sort_nodes(current_node.get(children_field, []))

    sort_nodes(root_nodes)
    return root_nodes


def flatten_power_tree_items(items, id_field='id', parent_id_field='parent_id', sort_field='sort', children_field='children'):
    tree = build_power_tree_items(
        items,
        id_field=id_field,
        parent_id_field=parent_id_field,
        sort_field=sort_field,
        children_field=children_field,
    )
    flat_nodes = []

    def walk(nodes):
        for node in nodes:
            current_node = dict(node)
            children = current_node.pop(children_field, [])
            flat_nodes.append(current_node)
            walk(children)

    walk(tree)
    return flat_nodes
