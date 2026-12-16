from functools import wraps
from flask import jsonify, make_response, request
from flask_security import Security, SQLAlchemyUserDatastore, current_user
from flask_security.utils import verify_hash
from .models import db


def _log_auth_block(message, http_status):
    from src.audit import record_log
    module = request.path.strip('/').split('/')[2] if len(request.path.strip('/').split('/')) > 2 else 'auth'
    record_log(
        module=module,
        action=f"{request.method}_{module.upper()}",
        outcome='FAILED',
        http_status=http_status,
        message=message,
        failure_stage='AUTH_OR_PERMISSION',
    )


def get_user_role(user = None):
    target_user = user or current_user
    if not target_user or not getattr(target_user, 'is_authenticated', False):
        return None
    
    return target_user.roles[0] if getattr(target_user, 'roles', None) else None


def get_user_permissions(user = None):
    with db.session.no_autoflush:
        role = get_user_role(user)
        if not role:
            return set()
        return {p.name for p in role.permissions}


def has_permission(permission_name, user = None):
    return permission_name in get_user_permissions(user)


def get_user_scope(user = None):
    role = get_user_role(user)
    return role.scope if role else None


def get_user_store_ids(user = None):
    with db.session.no_autoflush:
        target_user = user or current_user
        if not target_user or not getattr(target_user, 'is_authenticated', False):
            return []
        return [s.id for s in getattr(target_user, 'stores', []) or []]


def active_tenant_required(fn):
    """Blocks deactivated users and users belonging to an INACTIVE company with 403."""
    @wraps(fn)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return make_response(jsonify({'error': True, 'message': 'Unauthorized: Invalid or missing token'}), 401)
        if not current_user.active:
            msg = 'User account is inactive'
            _log_auth_block(msg, 403)
            return make_response(jsonify({'error': True, 'message': msg}), 403)
        if current_user.company_id and (not current_user.company or not current_user.company.is_active):
            msg = 'Company is inactive'
            _log_auth_block(msg, 403)
            return make_response(jsonify({'error': True, 'message': msg}), 403)
        return fn(*args, **kwargs)
    return decorated


class AppSecurity(Security):
    def init_app(self, app, datastore=None, **kwargs):
        from src.user import models
        global user_data_store
        user_data_store = datastore or SQLAlchemyUserDatastore(models.db, models.User, models.Role)
        state = super().init_app(app, datastore=user_data_store, **kwargs)

        @state.unauthorized_handler
        def unauthorized_callback():
            if current_user.is_authenticated:
                msg = 'Forbidden: Insufficient permissions'
                _log_auth_block(msg, 403)
                return make_response(jsonify({'error': True, 'message': msg}), 403)
            return make_response(jsonify({'error': True, 'message': 'Unauthorized: Invalid or missing token'}), 401)

        @state.login_manager.request_loader
        def load_user_from_request(request):
            token = request.headers.get(state.token_authentication_header)
            if token and token.lower().startswith('bearer '):
                token = token[7:].strip()

            if not token:
                token = request.cookies.get('auth_token')

            if token:
                try:
                    data = state.remember_token_serializer.loads(token, max_age=state.token_max_age)
                    user = state.datastore.find_user(id=data[0])
                    if user and verify_hash(data[1], user.password):
                        return user
                except Exception:
                    pass

            return state.login_manager.anonymous_user()

        return state


user_data_store = None
security = AppSecurity()
