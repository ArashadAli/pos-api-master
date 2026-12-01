from flask_restful import Resource
from flask_security import auth_token_required, current_user
from flask_security.utils import verify_and_update_password, login_user, logout_user
from flask import request, jsonify, make_response
from src import BaseView, AssociationView, api
from src.audit import record_log
from src.utils.methods import List
from src.utils.security import active_tenant_required
from .resources import UserResource, UserRoleResource, RoleResource, PermissionResource
from .models import User


PLATFORM_PERMISSIONS = [
    'view_dashboard',
    'view_company',
    'add_company',
    'change_company',
    'change_company_status',
    'view_log',
]

COMPANY_ADMIN_PERMISSIONS = [
    'view_dashboard',
    'view_role', 'add_role', 'change_role',
    'view_user', 'add_user', 'change_user', 'change_user_status', 'assign_user_manager',
    'view_store', 'add_store', 'change_store', 'change_store_status', 'assign_store_user',
    'view_rider', 'add_rider', 'change_rider', 'change_rider_status', 'map_rider_store',
    'view_log',
]


@api.register()
class UserView(BaseView):

    @classmethod
    def get_resource(cls):
        return UserResource


@api.register()
class RoleView(BaseView):

    api_methods = [List]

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


class UserLoginResource(Resource):

    model = User

    def post(self):
        data = request.get_json(silent=True) or {}
        email = data.get('email')
        password = data.get('password')
        if not email or not password:
            msg = 'Email and password are required'
            record_log('auth', 'LOGIN', 'FAILED', 400, msg, failure_stage='SCHEMA_VALIDATION', payload=data, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        user = self.model.query.filter(self.model.email == email.strip().lower()).first()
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

        if user.company_id and (not user.company or user.company.status != 'ACTIVE'):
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


class CurrentUserResource(Resource):
    method_decorators = [active_tenant_required, auth_token_required]

    def get(self):
        role_obj = current_user.roles[0] if current_user.roles else None
        role_name = role_obj.name if role_obj else None

        if role_name == 'super_admin':
            scope = 'GLOBAL'
            permissions = PLATFORM_PERMISSIONS
            is_system = True
        elif role_name == 'company_admin':
            scope = 'COMPANY'
            permissions = COMPANY_ADMIN_PERMISSIONS
            is_system = True
        else:
            scope = getattr(role_obj, 'scope', 'COMPANY') if role_obj else 'COMPANY'
            permissions = ['view_dashboard', 'view_log']
            is_system = False

        company_data = None
        if current_user.company_id and current_user.company:
            company_data = {
                'id': current_user.company.id,
                'name': current_user.company.name,
                'code': current_user.company.code,
                'status': current_user.company.status,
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
                    'id': role_obj.id if role_obj else None,
                    'name': role_name,
                    'scope': scope,
                    'is_system': is_system,
                } if role_obj else None,
                'permissions': permissions,
                'store_ids': list(getattr(current_user, 'store_ids', []) or []),
            }
        }), 200)


class UserLogoutResource(Resource):

    def post(self):
        logout_user()
        resp = make_response(jsonify({'success': True, 'message': 'Logged out successfully'}), 200)
        resp.delete_cookie('auth_token')
        return resp


api.add_resource(UserLoginResource, '/login/', endpoint='login')
api.add_resource(CurrentUserResource, '/me', endpoint='current_user')
api.add_resource(UserLogoutResource, '/logout/', endpoint='api_logout')
