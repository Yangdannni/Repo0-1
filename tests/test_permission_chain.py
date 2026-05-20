import os
import tempfile
import unittest

from flask import jsonify

from applications import create_app
from applications.common.utils.rights import authorize
from applications.extensions import db
from applications.models import Power, Role, User


class PermissionChainTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, 'permission-chain.sqlite3')
        self.session_dir = os.path.join(self.temp_dir.name, 'flask-session')
        os.makedirs(self.session_dir, exist_ok=True)

        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
            SQLALCHEMY_DATABASE_URI=f'sqlite:///{self.db_path}',
            SESSION_FILE_DIR=self.session_dir,
            SUPERADMIN='test_superadmin'
        )
        self._register_test_routes()

        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self._seed_data()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
        self.temp_dir.cleanup()

    def _register_test_routes(self):
        def protected_old():
            return jsonify(success=True, code='old')

        def protected_new():
            return jsonify(success=True, code='new')

        def protected_super_only():
            return jsonify(success=True, code='super')

        self.app.add_url_rule(
            '/__test/protected/old',
            endpoint='permission_chain_protected_old',
            view_func=authorize('test:permission:removed')(protected_old)
        )
        self.app.add_url_rule(
            '/__test/protected/new',
            endpoint='permission_chain_protected_new',
            view_func=authorize('test:permission:added')(protected_new)
        )
        self.app.add_url_rule(
            '/__test/protected/super',
            endpoint='permission_chain_protected_super',
            view_func=authorize('test:permission:super-only')(protected_super_only)
        )

    def _seed_data(self):
        self.power_keep = Power(
            name='保留菜单',
            type='1',
            code='test:permission:keep',
            url='/test/menu/keep',
            open_type='_iframe',
            parent_id=0,
            icon='layui-icon-home',
            sort=1,
            enable=1
        )
        self.power_removed = Power(
            name='旧权限菜单',
            type='1',
            code='test:permission:removed',
            url='/test/menu/removed',
            open_type='_iframe',
            parent_id=0,
            icon='layui-icon-set',
            sort=2,
            enable=1
        )
        self.power_added = Power(
            name='新权限菜单',
            type='1',
            code='test:permission:added',
            url='/test/menu/added',
            open_type='_iframe',
            parent_id=0,
            icon='layui-icon-star',
            sort=3,
            enable=1
        )
        db.session.add_all([self.power_keep, self.power_removed, self.power_added])

        self.role = Role(
            name='测试角色',
            code='test-role',
            enable=1,
            sort=1,
            details='用于权限链路测试'
        )
        self.role.power = [self.power_keep, self.power_removed]
        db.session.add(self.role)

        self.user = User(
            username='permission_user',
            realname='权限链路普通用户',
            enable=1
        )
        self.user.set_password('123456')
        self.user.role.append(self.role)
        db.session.add(self.user)

        self.super_admin = User(
            username=self.app.config['SUPERADMIN'],
            realname='测试超级管理员',
            enable=1
        )
        self.super_admin.set_password('123456')
        db.session.add(self.super_admin)
        db.session.commit()

    def _login(self, client, username, password='123456', captcha='testcode'):
        with client.session_transaction() as sess:
            sess['code'] = captcha
        return client.post(
            '/system/passport/login',
            data={
                'username': username,
                'password': password,
                'captcha': captcha
            },
            headers={'User-Agent': 'permission-test-client'}
        )

    def _get_session_permissions(self, client):
        with client.session_transaction() as sess:
            return list(sess.get('permissions', []))

    def _set_session_permissions(self, client, permissions):
        with client.session_transaction() as sess:
            sess['permissions'] = permissions

    def _menu_codes(self, client):
        response = client.get('/system/rights/menu')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        return [item['code'] for item in data]

    def test_login_writes_permissions_into_session(self):
        client = self.app.test_client()

        response = self._login(client, self.user.username)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()['success'])
        self.assertEqual(
            set(self._get_session_permissions(client)),
            {'test:permission:keep', 'test:permission:removed'}
        )

    def test_authorize_depends_on_session_permissions_for_normal_user(self):
        client = self.app.test_client()
        self._login(client, self.user.username)
        self._set_session_permissions(client, ['test:permission:removed'])

        allowed = client.get('/__test/protected/old')
        denied = client.get('/__test/protected/new')

        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.get_json()['code'], 'old')
        self.assertEqual(denied.status_code, 403)

    def test_super_admin_does_not_depend_on_session_permissions(self):
        client = self.app.test_client()
        response = self._login(client, self.super_admin.username)

        self.assertEqual(response.status_code, 200)
        self._set_session_permissions(client, [])

        allowed = client.get('/__test/protected/super')

        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.get_json()['code'], 'super')

    def test_menu_comes_from_role_powers_not_from_session_permissions(self):
        client = self.app.test_client()
        self._login(client, self.user.username)
        self._set_session_permissions(client, ['fake:permission:only-in-session'])

        menu_codes = self._menu_codes(client)

        self.assertEqual(set(menu_codes), {'test:permission:keep', 'test:permission:removed'})
        self.assertNotIn('fake:permission:only-in-session', menu_codes)

    def test_role_permission_change_does_not_refresh_logged_in_user_session(self):
        user_client = self.app.test_client()
        admin_client = self.app.test_client()

        self._login(user_client, self.user.username)
        before_permissions = self._get_session_permissions(user_client)
        self.assertEqual(set(before_permissions), {'test:permission:keep', 'test:permission:removed'})

        admin_login = self._login(admin_client, self.super_admin.username)
        self.assertTrue(admin_login.get_json()['success'])
        update_response = admin_client.put(
            '/system/role/saveRolePower',
            data={
                'roleId': str(self.role.id),
                'powerIds': f'{self.power_keep.id},{self.power_added.id}'
            }
        )

        self.assertEqual(update_response.status_code, 200)
        self.assertTrue(update_response.get_json()['success'])
        self.assertEqual(
            set(self._get_session_permissions(user_client)),
            {'test:permission:keep', 'test:permission:removed'}
        )

    def test_menu_and_authorize_can_be_inconsistent_after_role_permission_change(self):
        user_client = self.app.test_client()
        admin_client = self.app.test_client()

        self._login(user_client, self.user.username)
        self._login(admin_client, self.super_admin.username)
        admin_client.put(
            '/system/role/saveRolePower',
            data={
                'roleId': str(self.role.id),
                'powerIds': f'{self.power_keep.id},{self.power_added.id}'
            }
        )

        menu_codes = self._menu_codes(user_client)
        old_api_response = user_client.get('/__test/protected/old')
        new_api_response = user_client.get('/__test/protected/new')

        self.assertEqual(set(menu_codes), {'test:permission:keep', 'test:permission:added'})
        self.assertNotIn('test:permission:removed', menu_codes)
        self.assertEqual(old_api_response.status_code, 200)
        self.assertEqual(new_api_response.status_code, 403)


if __name__ == '__main__':
    unittest.main()
