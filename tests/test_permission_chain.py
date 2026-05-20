import pytest
from datetime import datetime
from flask import session
from flask_login import current_user
from applications.extensions import db
from applications.models import User, Role, Power
from applications.common.utils.rights import authorize
from tests.conftest import login


class TestPermissionChain:
    """权限链路测试类，用于验证角色权限变更后接口和菜单权限的一致性问题"""

    def _create_test_data(self, app):
        """创建测试用的用户、角色和权限数据"""
        power1 = Power(
            name='测试权限1',
            type='1',
            code='test:permission:1',
            url='/test/permission1',
            parent_id=0,
            sort=1,
            enable=1,
            create_time=datetime.now(),
            update_time=datetime.now()
        )
        power2 = Power(
            name='测试权限2',
            type='1',
            code='test:permission:2',
            url='/test/permission2',
            parent_id=0,
            sort=2,
            enable=1,
            create_time=datetime.now(),
            update_time=datetime.now()
        )
        power3 = Power(
            name='测试权限3',
            type='1',
            code='test:permission:3',
            url='/test/permission3',
            parent_id=0,
            sort=3,
            enable=1,
            create_time=datetime.now(),
            update_time=datetime.now()
        )
        db.session.add_all([power1, power2, power3])
        db.session.flush()
        
        role = Role(
            name='测试角色',
            code='test_role',
            enable=1,
            sort=1,
            create_time=datetime.now(),
            update_time=datetime.now()
        )
        role.power = [power1, power2]
        db.session.add(role)
        db.session.flush()
        
        user = User(
            username='test_user',
            realname='测试普通用户',
            enable=1
        )
        user.set_password('123456')
        user.role = [role]
        db.session.add(user)
        db.session.commit()
        
        super_admin = User(
            username='test_superadmin',
            realname='测试超级管理员',
            enable=1
        )
        super_admin.set_password('123456')
        db.session.add(super_admin)
        db.session.commit()
        
        return {
            'user': user,
            'super_admin': super_admin,
            'role': role,
            'power1': power1,
            'power2': power2,
            'power3': power3
        }

    def test_login_saves_permissions_to_session(self, app, client):
        """测试 1: 登录成功后，session 中会写入 permissions"""
        data = self._create_test_data(app)
        
        with client:
            resp = login(client, 'test_user', '123456')
            assert resp.status_code == 200
            
            assert 'permissions' in session
            permissions = session['permissions']
            assert isinstance(permissions, list)
            assert len(permissions) == 2
            assert 'test:permission:1' in permissions
            assert 'test:permission:2' in permissions

    def test_authorize_depends_on_session_permissions(self, app, client):
        """测试 2: 普通用户访问受保护接口时，authorize 会依赖 session['permissions']"""
        data = self._create_test_data(app)
        
        with app.test_request_context():
            with client:
                login(client, 'test_user', '123456')
                
                session_perms = session.get('permissions', [])
                assert 'test:permission:1' in session_perms
                assert 'test:permission:2' in session_perms
                assert 'test:permission:3' not in session_perms
                
                @app.route('/test/protected1')
                @authorize('test:permission:1')
                def protected1():
                    return {'code': 200, 'msg': 'success'}
                
                @app.route('/test/protected3')
                @authorize('test:permission:3')
                def protected3():
                    return {'code': 200, 'msg': 'success'}
                
                resp1 = client.get('/test/protected1')
                assert resp1.status_code != 403
                
                resp3 = client.get('/test/protected3')
                assert resp3.status_code == 403

    def test_super_admin_bypasses_session_permissions(self, app, client):
        """测试 3: 超级管理员不依赖普通 session 权限列表也能通过权限判断"""
        app.config['SUPERADMIN'] = 'test_superadmin'
        data = self._create_test_data(app)
        
        with app.test_request_context():
            with client:
                login(client, 'test_superadmin', '123456')
                
                @app.route('/test/super/protected')
                @authorize('some:random:permission:not:in:session')
                def super_protected():
                    return {'code': 200, 'msg': 'success'}
                
                resp = client.get('/test/super/protected')
                assert resp.status_code != 403

    def test_menu_comes_from_db_not_session(self, app, client):
        """测试 4: 普通用户侧边栏菜单来自角色关联权限，而不是直接来自 session['permissions']"""
        data = self._create_test_data(app)
        
        with client:
            login(client, 'test_user', '123456')
            
            resp = client.get('/rights/menu')
            assert resp.status_code == 200
            
            menu_data = resp.get_json()
            menu_codes = [item['code'] for item in menu_data]
            assert 'test:permission:1' in menu_codes
            assert 'test:permission:2' in menu_codes

    def test_session_permissions_not_updated_after_role_change(self, app, client):
        """测试 5: 修改角色权限后，已登录用户的 session 权限不会自动更新"""
        data = self._create_test_data(app)
        role = data['role']
        power3 = data['power3']
        
        with client:
            login(client, 'test_user', '123456')
            
            session_perms_before = session.get('permissions', []).copy()
            assert 'test:permission:1' in session_perms_before
            assert 'test:permission:2' in session_perms_before
            assert 'test:permission:3' not in session_perms_before
            
            with app.app_context():
                role_obj = Role.query.get(role.id)
                power3_obj = Power.query.get(power3.id)
                role_obj.power.append(power3_obj)
                db.session.commit()
            
            session_perms_after = session.get('permissions', [])
            assert session_perms_after == session_perms_before
            assert 'test:permission:3' not in session_perms_after

    def test_inconsistency_between_menu_and_authorize(self, app, client):
        """测试 6: 修改角色权限后，菜单接口和接口 authorize 可能出现不一致"""
        data = self._create_test_data(app)
        role = data['role']
        power3 = data['power3']
        power2 = data['power2']
        
        with app.test_request_context():
            with client:
                login(client, 'test_user', '123456')
                
                with app.app_context():
                    role_obj = Role.query.get(role.id)
                    power2_obj = Power.query.get(power2.id)
                    power3_obj = Power.query.get(power3.id)
                    role_obj.power.remove(power2_obj)
                    role_obj.power.append(power3_obj)
                    db.session.commit()
                
                menu_resp = client.get('/rights/menu')
                menu_data = menu_resp.get_json()
                menu_codes = [item['code'] for item in menu_data]
                assert 'test:permission:3' in menu_codes
                assert 'test:permission:2' not in menu_codes
                
                @app.route('/test/protected2')
                @authorize('test:permission:2')
                def protected2():
                    return {'code': 200, 'msg': 'success'}
                
                @app.route('/test/protected3')
                @authorize('test:permission:3')
                def protected3():
                    return {'code': 200, 'msg': 'success'}
                
                resp2 = client.get('/test/protected2')
                assert resp2.status_code != 403
                
                resp3 = client.get('/test/protected3')
                assert resp3.status_code == 403

    def test_fixture_data_independent_of_production(self, app):
        """测试 7: 测试中应构造独立的用户、角色和权限数据，避免依赖生产固定 id"""
        data = self._create_test_data(app)
        
        assert data['user'].id is not None
        assert data['role'].id is not None
        assert data['power1'].id is not None
        
        assert data['user'].username == 'test_user'
        assert data['role'].name == '测试角色'
        assert data['power1'].code == 'test:permission:1'
        
        assert data['user'].username not in ['admin', 'superadmin']
        assert data['role'].name not in ['管理员', '超级管理员']
