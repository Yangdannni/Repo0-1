import datetime
from marshmallow import Schema
from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from applications.extensions import db, ma


class LogicalDeleteMixin(object):
    """
    逻辑删除混入类，为模型提供软删除功能。

    示例：
        class Test(db.Model, LogicalDeleteMixin):
            __tablename__ = 'admin_test'
            id = db.Column(db.Integer, primary_key=True, comment='角色ID')

        # 软删除
        Test.query.filter_by(id=1).soft_delete()

        # 查询所有未删除的记录
        Test.query.logic_all()
    """
    create_at = db.Column(db.DateTime, default=datetime.datetime.now, comment='创建时间')
    update_at = db.Column(db.DateTime, default=datetime.datetime.now, onupdate=datetime.datetime.now, comment='更新时间')
    delete_at = db.Column(db.DateTime, comment='删除时间')


def auto_model_jsonify(data, model: db.Model):
    """
    自动序列化模型数据为 JSON 格式，无需手动定义 Schema。

    示例：
        power_data = curd.auto_model_jsonify(model=Dept, data=dept)

    :param data: 需要序列化的 SQLAlchemy 查询结果。
    :param model: SQLAlchemy 模型类。
    :return: 返回序列化后的 JSON 数据。
    """
    def get_model():
        return model

    class AutoSchema(SQLAlchemyAutoSchema):
        class Meta(Schema):
            model = get_model()
            include_fk = True  # 包含外键
            include_relationships = True  # 包含关联关系
            load_instance = True  # 反序列化时加载为模型实例

    common_schema = AutoSchema(many=True)  # 支持序列化多个对象
    output = common_schema.dump(data)
    return output


def model_to_dicts(schema: ma.Schema, data):
    """
    使用指定的 Schema 序列化 SQLAlchemy 查询结果。

    :param schema: Marshmallow Schema 类。
    :param data: SQLAlchemy 查询结果。
    :return: 返回序列化后的数据，返回字典。
    """
    common_schema = schema(many=True)  # 支持序列化多个对象
    output = common_schema.dump(data)
    return output


def get_one_by_id(model: db.Model, id):
    """
    根据 ID 查询单个记录。

    :param model: SQLAlchemy 模型类。
    :param id: 记录的主键 ID。
    :return: 返回查询到的记录，如果未找到则返回 None。
    """
    return model.query.filter_by(id=id).first()


def delete_one_by_id(model: db.Model, id):
    """
    根据 ID 删除单个记录。

    :param model: SQLAlchemy 模型类。
    :param id: 记录的主键 ID。
    :return: 返回删除操作影响的行数。
    """
    r = model.query.filter_by(id=id).delete()
    db.session.commit()
    return r


def enable_status(model: db.Model, id):
    """
    启用指定 ID 的记录。

    :param model: SQLAlchemy 模型类。
    :param id: 记录的主键 ID。
    :return: 如果操作成功返回 True，否则返回 False。
    """
    enable = 1
    role = model.query.filter_by(id=id).update({"enable": enable})
    if role:
        db.session.commit()
        return True
    return False


def disable_status(model: db.Model, id):
    """
    停用指定 ID 的记录。

    :param model: SQLAlchemy 模型类。
    :param id: 记录的主键 ID。
    :return: 如果操作成功返回 True，否则返回 False。
    """
    enable = 0
    role = model.query.filter_by(id=id).update({"enable": enable})
    if role:
        db.session.commit()
        return True
    return False


def build_tree_from_list(data, id_field='id', parent_id_field='parent_id', sort_field='sort', children_field='children'):
    """
    从列表数据构建树形结构。

    :param data: 包含树形节点的列表
    :param id_field: 节点 ID 字段名
    :param parent_id_field: 父节点 ID 字段名
    :param sort_field: 排序字段名
    :param children_field: 子节点字段名
    :return: 树的根节点列表
    """
    # 创建节点索引
    node_map = {}
    for item in data:
        item[children_field] = []
        node_map[item[id_field]] = item

    # 构建树形结构
    root_nodes = []
    for item in data:
        parent_id = item[parent_id_field] if item[parent_id_field] != 0 else None
        if parent_id is None:
            root_nodes.append(item)
        else:
            if parent_id in node_map:
                node_map[parent_id][children_field].append(item)

    # 排序
    def sort_nodes(nodes):
        if sort_field:
            nodes.sort(key=lambda x: x[sort_field])
        for node in nodes:
            if node[children_field]:
                sort_nodes(node[children_field])

    sort_nodes(root_nodes)
    return root_nodes


def build_tree_ordered_dict(data, id_field='id', parent_id_field='parent_id', sort_field='sort', children_field='children'):
    """
    使用 OrderedDict 方式构建树形结构（与 rights.py 原逻辑保持一致）。

    :param data: 包含树形节点的列表
    :param id_field: 节点 ID 字段名
    :param parent_id_field: 父节点 ID 字段名
    :param sort_field: 排序字段名
    :param children_field: 子节点字段名
    :return: 树的根节点列表
    """
    from collections import OrderedDict
    import copy

    # 先排序：按 parent_id 和 id 倒序
    data.sort(key=lambda x: (x[parent_id_field], x[id_field]), reverse=True)

    menu_dict = OrderedDict()
    for _dict in data:
        if _dict[id_field] in menu_dict:
            # 当前节点添加子节点
            _dict[children_field] = copy.deepcopy(menu_dict[_dict[id_field]])
            if sort_field:
                _dict[children_field].sort(key=lambda item: item[sort_field])
            # 删除子节点
            del menu_dict[_dict[id_field]]

        if _dict[parent_id_field] not in menu_dict:
            menu_dict[_dict[parent_id_field]] = [_dict]
        else:
            menu_dict[_dict[parent_id_field]].append(_dict)

    # 获取根节点（parent_id 为 0）并排序
    root_nodes = menu_dict.get(0, [])
    if sort_field:
        root_nodes.sort(key=lambda item: item[sort_field])

    return root_nodes