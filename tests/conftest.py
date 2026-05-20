import tempfile
import os
import pytest

from applications import create_app
from applications.extensions import db
from applications.models import User, Role, Power


@pytest.fixture
def app():
    app = create_app()
    db_fd, db_path = tempfile.mkstemp()
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI=f'sqlite:///{db_path}',
        WTF_CSRF_ENABLED=False
    )
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def app_ctx(app):
    with app.app_context():
        yield


def login(client, username, password):
    return client.post('/passport/login', data={
        'username': username,
        'password': password,
        'remember-me': '',
        'captcha': 'test'
    }, follow_redirects=True)
