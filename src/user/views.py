from flask_restful import Resource
from flask_security.utils import verify_and_update_password, login_user
from flask import request, jsonify, make_response
from src import BaseView, AssociationView, api
from src.audit import record_log
from src.utils.methods import List
from .resources import UserResource, UserRoleResource, RoleResource, PermissionResource
from .models import User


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


api.add_resource(UserLoginResource, '/login/', endpoint='login')
