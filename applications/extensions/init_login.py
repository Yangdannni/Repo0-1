from flask_login import LoginManager


def init_login_manager(app):
    login_manager = LoginManager()
    login_manager.init_app(app)

    login_manager.login_view = 'system.passport.login'

    @login_manager.user_loader
    def load_user(user_id):
        from applications.models import User
        try:
            user = User.query.get(int(user_id))
        except (TypeError, ValueError):
            return None
        if user and user.enable == 1:
            return user
        return None
