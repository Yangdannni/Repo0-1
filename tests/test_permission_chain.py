import os
import tempfile
import unittest

from flask import jsonify

from applications import create_app
from applications.common.utils.rights import authorize
from applications.extensions import db
from applications.models import Power, Role, User


class PermissionChainTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = self._tmp.name

        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
            SQLALCHEMY_DATABASE_URI='sqlite:///' + os.path.join(base, 'db.sqlite3'),
            SESSION_FILE_DIR=os.path.join(base, 'flask_session'),
            SUPERADMIN='test_superadmin',
        )
        os.makedirs(self.app.config['SESSION_FILE_DIR'], exist_ok=True)

        self._register_test_endpoints()

        self._ctx = self.app.app_context()
        self._ctx.push()
        db.create_all()
        self._create_fixtures()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self._ctx.pop()
        self._tmp.cleanup()

    # ------------------------------------------------------------------
    # 测试辅助路由（只在此测试中注册，不影响业务蓝图）
    # ------------------------------------------------------------------
    def _register_test_endpoints(self):
        def _old():
            return jsonify(success=True, code='old')

        def _new():
            return jsonify(success=True, code='new')

        def _super():
            return jsonify(success=True, code='super')

        self.app.add_url_rule(
            '/__test/protected/old',
            endpoint='test_old',
            view_func=authorize('test:perm:removed')(_old),
        )
        self.app.add_url_rule(
            '/__test/protected/new',
            endpoint='test_new',
            view_func=authorize('test:perm:added')(_new),
        )
        self.app.add_url_rule(
            '/__test/protected/super',
            endpoint='test_super',
            view_func=authorize('test:perm:super-only')(_super),
        )

    # ------------------------------------------------------------------
    # 测试数据：全部由 setUp 构造，不与生产数据耦合
    # ------------------------------------------------------------------
    def _create_fixtures(self):
        self.p_keep = Power(name='保留权限', type='1',
                            code='test:perm:keep', url='/keep',
                            parent_id=0, sort=1, enable=1)
        self.p_removed = Power(name='旧权限', type='1',
                               code='test:perm:removed', url='/removed',
                               parent_id=0, sort=2, enable=1)
        self.p_added = Power(name='新权限', type='1',
                             code='test:perm:added', url='/added',
                             parent_id=0, sort=3, enable=1)
        db.session.add_all([self.p_keep, self.p_removed, self.p_added])

        self.role = Role(name='测试角色', code='test_role',
                         enable=1, sort=1, details='权限链路测试')
        self.role.power = [self.p_keep, self.p_removed]
        db.session.add(self.role)

        self.normal_user = User(username='test_user', realname='普通用户', enable=1)
        self.normal_user.set_password('123456')
        self.normal_user.role.append(self.role)
        db.session.add(self.normal_user)

        self.super_user = User(username=self.app.config['SUPERADMIN'],
                               realname='超级管理员', enable=1)
        self.super_user.set_password('123456')
        db.session.add(self.super_user)

        db.session.commit()

    # ------------------------------------------------------------------
    # 工具方法
    # ------------------------------------------------------------------
    def _login(self, client, username, password='123456'):
        with client.session_transaction() as s:
            s['code'] = 'testcode'
        return client.post(
            '/system/passport/login',
            data={'username': username, 'password': password, 'captcha': 'testcode'},
        )

    def _perms(self, client):
        with client.session_transaction() as s:
            return sorted(s.get('permissions', []))

    def _set_perms(self, client, perms):
        with client.session_transaction() as s:
            s['permissions'] = list(perms)

    def _menu_codes(self, client):
        resp = client.get('/system/rights/menu')
        self.assertEqual(resp.status_code, 200)
        return sorted(item['code'] for item in resp.get_json())

    # ==================================================================
    # 测试用例
    # ==================================================================

    def test_login_puts_permissions_in_session(self):
        """登录成功后 session 中写入 permissions"""
        c = self.app.test_client()
        resp = self._login(c, self.normal_user.username)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()['success'])
        self.assertEqual(
            self._perms(c),
            ['test:perm:keep', 'test:perm:removed'],
        )

    def test_authorize_uses_session_permissions(self):
        """authorize 依赖 session['permissions']，而非实时查询数据库"""
        c = self.app.test_client()
        self._login(c, self.normal_user.username)
        self._set_perms(c, ['test:perm:removed'])

        ok = c.get('/__test/protected/old')
        denied = c.get('/__test/protected/new')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()['code'], 'old')
        self.assertEqual(denied.status_code, 403)

    def test_super_admin_bypasses_session_permissions(self):
        """超级管理员不依赖普通 session 权限列表"""
        c = self.app.test_client()
        resp = self._login(c, self.super_user.username)
        self.assertEqual(resp.status_code, 200)

        self._set_perms(c, [])

        ok = c.get('/__test/protected/super')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()['code'], 'super')

    def test_menu_reads_role_powers_not_session(self):
        """菜单接口读取的是角色关联权限（db），而非 session['permissions']"""
        c = self.app.test_client()
        self._login(c, self.normal_user.username)
        self._set_perms(c, ['fake:only:in:session'])

        codes = self._menu_codes(c)
        self.assertEqual(codes, ['test:perm:keep', 'test:perm:removed'])

    def test_session_not_refreshed_after_role_permission_change(self):
        """修改角色权限后，已登录用户的 session 不会自动更新"""
        user_c = self.app.test_client()
        admin_c = self.app.test_client()

        self._login(user_c, self.normal_user.username)
        before = self._perms(user_c)
        self.assertEqual(before, ['test:perm:keep', 'test:perm:removed'])

        self._login(admin_c, self.super_user.username)
        resp = admin_c.put(
            '/system/role/saveRolePower',
            data={
                'roleId': str(self.role.id),
                'powerIds': f'{self.p_keep.id},{self.p_added.id}',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()['success'])

        after = self._perms(user_c)
        self.assertEqual(after, before)

    def test_menu_and_authorize_diverge_after_role_change(self):
        """修改角色权限后，菜单已变而 authorize 仍用旧 session → 不一致"""
        user_c = self.app.test_client()
        admin_c = self.app.test_client()

        self._login(user_c, self.normal_user.username)
        self._login(admin_c, self.super_user.username)

        admin_c.put(
            '/system/role/saveRolePower',
            data={
                'roleId': str(self.role.id),
                'powerIds': f'{self.p_keep.id},{self.p_added.id}',
            },
        )

        # 菜单已反映变更
        codes = self._menu_codes(user_c)
        self.assertEqual(codes, ['test:perm:added', 'test:perm:keep'])

        # authorize 仍使用旧 session → 旧接口可访问、新接口被拒绝
        ok = user_c.get('/__test/protected/old')
        denied = user_c.get('/__test/protected/new')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(denied.status_code, 403)


if __name__ == '__main__':
    unittest.main()
