from flask_security import auth_token_required, current_user
from flask_security.utils import verify_and_update_password, login_user, logout_user
from flask import request, jsonify, make_response
from src import BaseView, AssociationView, api, bp, db
from src.audit import record_log
from src.utils.methods import List, Fetch, Create, Update, Delete
from src.utils.security import active_tenant_required, has_permission, get_user_store_ids
from .resources import UserResource, UserRoleResource, RoleResource, PermissionResource
from .models import User, Permission, Role, UserRole
from sqlalchemy import func


@api.register()
class UserView(BaseView):
    api_methods = [List, Fetch, Create, Update]

    @classmethod
    def get_resource(cls):
        return UserResource


@api.register()
class RoleView(BaseView):

    api_methods = [List, Fetch, Create, Update, Delete]

    @classmethod
    def get_resource(cls):
        return RoleResource


@api.register()
class PermissionView(BaseView):

    api_methods = [List]

    @classmethod
    def get_resource(cls):
        return PermissionResource


@api.register()
class UserRoleAssociationView(AssociationView):

    @classmethod
    def get_resource(cls):
        return UserRoleResource


@bp.route('/login/', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get('email')
    password = data.get('password')
    if not email or not password:
        msg = 'Email and password are required'
        record_log('auth', 'LOGIN', 'FAILED', 400, msg, failure_stage='SCHEMA_VALIDATION', payload=data, level='PLATFORM')
        return make_response(jsonify({'error': True, 'message': msg}), 400)

    user = User.query.filter(User.email == email.strip().lower()).first()
    target_level = 'COMPANY' if (user and user.company_id) else 'PLATFORM'
    target_company_id = user.company_id if user else None

    if not user or not verify_and_update_password(password, user):
        record_log(
            'auth', 'LOGIN', 'FAILED', 403,
            f"Failed login attempt for '{email}'",
            failure_stage='AUTH_OR_PERMISSION', payload=data,
            level=target_level, company_id=target_company_id, actor=user
        )
        return make_response(jsonify({'error': True, 'message': 'Invalid email or password'}), 403)

    if not user.active:
        msg = f"Blocked login for inactive user '{user.email}'"
        record_log('auth', 'LOGIN', 'FAILED', 403, msg, failure_stage='BUSINESS_RULE', payload=data, level=target_level, company_id=target_company_id, actor=user)
        return make_response(jsonify({'error': True, 'message': 'User account is inactive'}), 403)

    if user.company_id and (not user.company or not user.company.is_active):
        msg = f"Blocked login for '{user.email}' because company is INACTIVE"
        record_log('auth', 'LOGIN', 'FAILED', 403, msg, failure_stage='BUSINESS_RULE', payload=data, level='COMPANY', company_id=user.company_id, actor=user)
        return make_response(jsonify({'error': True, 'message': 'Company is inactive'}), 403)

    login_user(user)
    token = user.get_auth_token()
    record_log(
        'auth', 'LOGIN', 'SUCCESS', 200,
        f"User '{user.email}' logged in successfully",
        entity_id=user.id, payload=data,
        level=target_level, company_id=target_company_id, actor=user
    )
    resp = make_response(jsonify({
        'id': user.id,
        'company_id': user.company_id,
        'authentication_token': token
    }), 200)
    resp.set_cookie('auth_token', token, httponly=True, samesite='Lax')
    return resp


@bp.route('/me', methods=['GET'])
@auth_token_required
@active_tenant_required
def get_me():
    role_obj = current_user.roles[0] if current_user.roles else None
    permissions = [p.name for p in role_obj.permissions] if role_obj else []

    company_data = None
    if current_user.company_id and current_user.company:
        company_data = {
            'id': current_user.company.id,
            'name': current_user.company.name,
            'code': current_user.company.code,
            'is_active': current_user.company.is_active,
        }

    return make_response(jsonify({
        'success': True,
        'data': {
            'id': current_user.id,
            'name': current_user.name,
            'email': current_user.email,
            'mobile_number': current_user.mobile_number,
            'company_id': current_user.company_id,
            'company': company_data,
            'role': {
                'id': role_obj.id,
                'name': role_obj.name,
                'scope': role_obj.scope,
                'is_system': role_obj.is_system,
            } if role_obj else None,
            'permissions': permissions,
            'store_ids': get_user_store_ids(current_user),
        }
    }), 200)


@bp.route('/logout/', methods=['POST'])
def logout():
    logout_user()
    resp = make_response(jsonify({'success': True, 'message': 'Logged out successfully'}), 200)
    resp.delete_cookie('auth_token')
    return resp


@bp.route('/role/user-counts', methods=['GET'])
@auth_token_required
@active_tenant_required
def get_user_counts_by_role():
    if not (current_user.has_role('super_admin') or has_permission('view_role')):
        return make_response(jsonify({'error': True, 'message':'Forbidden'}), 403)
    
    query = (db.session.query(UserRole.role_id, func.count(User.id)).join(User, User.id == UserRole.user_id))
    if current_user.company_id:
        query = query.filter(User.company_id == current_user.company_id)
    
    rows = query.group_by(UserRole.role_id).all()
    counts = {str(role_id): int(count) for role_id, count in rows}
    return make_response(jsonify({'success': True, 'data': counts}), 200)
    
    