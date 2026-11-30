from src import ma, BaseSchema
from .models import User, Role, Permission, UserRole


class UserSchema(BaseSchema):
    class Meta:
        model = User
        exclude = ('updated_on', 'password', 'company')

    id = ma.String(dump_only=True)
    email = ma.Email(required=True)
    name = ma.String(required=True)
    mobile_number = ma.String(required=True)
    company_id = ma.String(dump_only=True)
    created_by = ma.String(dump_only=True)
    roles = ma.Nested('RoleSchema', many=True, dump_only=True, only=('id', 'name'))


class RoleSchema(BaseSchema):
    class Meta:
        model = Role
        exclude = ('updated_on', 'created_on', 'users')

    id = ma.String(dump_only=True)
    name = ma.String(required=True)


class UserRoleSchema(BaseSchema):
    class Meta:
        model = UserRole
        exclude = ('created_on', 'updated_on')

    id = ma.String(dump_only=True)
    user_id = ma.String(required=True)
    role_id = ma.String(required=True)
    user = ma.Nested('UserSchema', many=False, dump_only=True)
    role = ma.Nested('RoleSchema', many=False, dump_only=True)


class PermissionSchema(BaseSchema):
    class Meta:
        model = Permission
        exclude = ('created_on', 'updated_on')

    id = ma.String(dump_only=True)
    name = ma.String(required=True)
