from marshmallow import post_load, pre_load, validate
from flask_security.utils import encrypt_password
from src import ma, BaseSchema
from .models import User, Role, Permission, UserRole, RolePermission
from .task import validate_and_get_role_permissions, validate_and_get_assignable_role, validate_manager_id


class UserSchema(BaseSchema):
    class Meta:
        model = User
        exclude = ('updated_on', 'company')

    id = ma.String(dump_only=True)
    email = ma.Email(required=True)
    name = ma.String(required=True, validate=validate.Length(min=1, max=55, error='Name must be between 1 and 55 characters'))
    mobile_number = ma.String(required=True, validate=validate.Length(min=7, max=15, error='Mobile number must be between 7 and 15 digits'))
    password = ma.String(required=True, load_only=True, validate=validate.Length(min=6, max=20, error='Password must be between 6 and 20 characters'))
    created_on = ma.DateTime(dump_only=True)
    active = ma.Boolean()
    company_id = ma.String(dump_only=True)
    manager_id = ma.String(allow_none=True)
    manager = ma.Nested('UserSchema', many=False, dump_only=True, only=('id', 'name', 'email'))
    created_by = ma.String(dump_only=True)
    roles = ma.Nested('RoleSchema', many=True, dump_only=True, only=('id', 'name', 'scope', 'is_system'))
    role_id = ma.String(load_only=True, required=True)
    stores = ma.Nested('StoreSchema', many=True, dump_only=True, only=('id', 'name', 'code'))
    store_ids = ma.List(ma.String(), load_only=True)

    @pre_load
    def clean_inputs(self, data):
        if isinstance(data, dict):
            for key in ('name', 'mobile_number'):
                if isinstance(data.get(key), str):
                    data[key] = data[key].strip()
            if isinstance(data.get('email'), str):
                data['email'] = data['email'].strip().lower()
        return data

    @post_load
    def make_instance(self, data, **kwargs):
        from src.store.task import validate_and_get_assignable_stores
        raw_password = data.pop('password', None)
        role_id = data.pop('role_id', None)
        store_ids = data.pop('store_ids', None)
        role = validate_and_get_assignable_role(role_id) if role_id is not None else None
        assigned_stores = validate_and_get_assignable_stores(store_ids) if store_ids is not None else None
        if 'manager_id' in data:
            target_id = self.instance.id if self.instance else None
            data['manager_id'] = validate_manager_id(data['manager_id'], target_user_id=target_id)
        user = super(UserSchema, self).make_instance(data, **kwargs)
        if raw_password:
            user.password = encrypt_password(raw_password)
        
        if role is not None:
            user.roles = [role]
        if assigned_stores is not None:
            user.stores = assigned_stores
        return user

class RoleSchema(BaseSchema):
    class Meta:
        model = Role
        exclude = ('updated_on', 'created_on', 'users')

    id = ma.String(dump_only=True)
    name = ma.String(required=True, validate = validate.Length(min=1, max=80))
    description = ma.String(allow_none=True)
    company_id = ma.String(dump_only=True)
    is_system = ma.Boolean(dump_only=True)
    scope = ma.String(
        required=True,
        validate=validate.OneOf(['COMPANY', 'STORE'], error='Scope must be COMPANY or STORE')
    )
    permissions = ma.Nested('PermissionSchema', many=True, dump_only=True)
    permission_ids=ma.List(ma.String(), load_only=True, required=True, validate=validate.Length(min=1, error='At least one permission is required'))

    @post_load
    def make_instance(self, data, **kwargs):
        permission_ids = data.pop('permission_ids', None)
        perms = validate_and_get_role_permissions(permission_ids) if permission_ids is not None else None
        role = super(RoleSchema, self).make_instance(data, **kwargs)
        if perms is not None:
            role.permissions = perms
        return role


class UserRoleSchema(BaseSchema):
    class Meta:
        model = UserRole
        exclude = ('created_on', 'updated_on')

    id = ma.String(dump_only=True)
    user_id = ma.String(required=True)
    role_id = ma.String(required=True)
    user = ma.Nested('UserSchema', many=False, dump_only=True)
    role = ma.Nested('RoleSchema', many=False, dump_only=True)


class RolePermissionSchema(BaseSchema):
    class Meta:
        model = RolePermission
        exclude = ('created_on', 'updated_on')

    id = ma.String(dump_only=True)
    role_id = ma.String(required=True)
    permission_id = ma.String(required=True)
    permission = ma.Nested('PermissionSchema', many=False, dump_only=True)


class PermissionSchema(BaseSchema):
    class Meta:
        model = Permission
        exclude = ('created_on', 'updated_on', 'roles')

    id = ma.String(dump_only=True)
    name = ma.String(required=True)
    module = ma.String(dump_only=True)
    action = ma.String(dump_only=True)
    level = ma.String(dump_only=True)
