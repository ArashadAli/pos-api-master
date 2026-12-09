from flask_security import current_user
from sqlalchemy import false, or_
from src.utils import ModelResource, operators as ops, AssociationModelResource
from .schemas import User, UserSchema, Role, RoleSchema, UserRole, UserRoleSchema, Permission, PermissionSchema
from src.utils.security import has_permission
from datetime import datetime
from flask import request


class UserResource(ModelResource):
    model = User
    schema = UserSchema

    auth_required = True

    optional = ('current_login_at', 'current_login_ip', 'created_on',
                'last_login_at', 'last_login_ip', 'login_count', 'confirmed_at')

    filters = {
        'name': [ops.Equal, ops.Contains],
        'email': [ops.Equal, ops.Contains],
        'active': [ops.Boolean],
        'manager_id': [ops.Equal],
        'id': [ops.Equal],
    }

    order_by = ['email', 'id', 'name', 'created_on', 'active']

    def has_read_permission(self, qs):
        if current_user.has_role('super_admin'):
            return qs.filter(User.company_id.is_(None))
        if current_user.company_id and has_permission('view_user'):
            return qs.filter(User.company_id == current_user.company_id)
        return qs.filter(false())

    def has_change_permission(self, obj):
        if not (current_user.company_id and obj.company_id == current_user.company_id):
            return False
        
        payload = request.get_json(silent=True) or {}
        if 'active' in payload and payload['active'] is False and obj.id == current_user.id:
            return False
        
        if set(payload.keys()) == {'active'}:
            return has_permission('change_user_status')

        if set(payload.keys()) == {'manager_id'}:
            return has_permission('assign_user_manager') or has_permission('change_user')

        if 'active' in payload and not has_permission('change_user_status'):
            return False
        
        return has_permission('change_user')

    def has_delete_permission(self, obj):
        return False

    def has_add_permission(self, objects):
        if not (current_user.company_id and has_permission('add_user')):
            return False
        for obj in objects:
            obj.company_id = current_user.company_id
            obj.created_by = current_user.id
            obj.active = True
            obj.confirmed_at = datetime.utcnow()
        return True

    def before_object_save(self, data):
        for obj in data:
            if isinstance(obj.get('name'), str):
                obj['name'] = obj['name'].strip()
            if isinstance(obj.get('email'), str):
                obj['email'] = obj['email'].strip().lower()
            if isinstance(obj.get('mobile_number'), str):
                obj['mobile_number'] = obj['mobile_number'].strip()
        return data


class PermissionResource(ModelResource):
    model = Permission
    schema = PermissionSchema

    auth_required = True

    filters = {
        'name': [ops.Equal, ops.Contains],
        'module': [ops.Equal, ops.In],
        'level': [ops.Equal],
    }

    order_by = ['module', 'name', 'id']

    def has_read_permission(self, qs):
        if current_user.has_role('super_admin'):
            return qs
        if current_user.company_id:
            return qs.filter(Permission.level == 'COMPANY')
        return qs.filter(false())

    def has_change_permission(self, obj):
        return False

    def has_delete_permission(self, obj):
        return False

    def has_add_permission(self, objects):
        return False


class RoleResource(ModelResource):
    model = Role
    schema = RoleSchema

    auth_required = True

    filters = {
        'name': [ops.Equal, ops.Contains],
        'scope': [ops.Equal],
        'is_system': [ops.Boolean],
        'id': [ops.Equal],
    }

    order_by = ['name', 'scope', 'id']

    def has_read_permission(self, qs):
        if current_user.has_role('super_admin'):
            return qs
        if current_user.company_id and (has_permission('view_role') or has_permission('add_user') or has_permission('change_user')):
            return qs.filter(
                or_(
                    Role.company_id == current_user.company_id,
                    (Role.company_id.is_(None) & (Role.name == 'company_admin'))
                )
            )
        return qs.filter(false())

    def has_change_permission(self, obj):
        if not (current_user.company_id and has_permission('change_role')):
            return False
        return obj.company_id == current_user.company_id and not obj.is_system

    def has_delete_permission(self, obj):
        if not (current_user.company_id and current_user.has_role('company_admin')):
            return False
        
        return obj.company_id == current_user.company_id and not obj.is_system and len(obj.users) == 0

    def has_add_permission(self, objects):
        if not (current_user.company_id and has_permission('add_role')):
            return False
        
        for obj in objects:
            obj.company_id = current_user.company_id
            obj.is_system = False
        
        return True

    def before_object_save(self, data):
        for obj in data:
            if isinstance(obj.get('name'), str):
                obj['name'] = obj['name'].strip()
            
            if isinstance(obj.get('description'), str):
                obj['description'] = obj['description'].strip()
        
        return data


class UserRoleResource(AssociationModelResource):
    model = UserRole
    schema = UserRoleSchema

    auth_required = True
    roles_accepted = ('super_admin', 'company_admin')

    def has_read_permission(self, qs):
        if current_user.company_id:
            return qs.join(User, UserRole.user_id == User.id).filter(User.company_id == current_user.company_id)
        return qs

    def has_change_permission(self, obj, data):
        if current_user.has_role('company_admin') and current_user.company_id:
            target_company = User.query.with_entities(User.company_id).filter(User.id == data['user_id']).scalar()
            return target_company == current_user.company_id
        return False

    def has_delete_permission(self, obj, data):
        if current_user.has_role('company_admin') and current_user.company_id:
            target_company = User.query.with_entities(User.company_id).filter(User.id == data['user_id']).scalar()
            return target_company == current_user.company_id
        return False

    def has_add_permission(self, obj, data):
        if current_user.has_role('company_admin') and current_user.company_id:
            target_company = User.query.with_entities(User.company_id).filter(User.id == data['user_id']).scalar()
            return target_company == current_user.company_id
        return False
