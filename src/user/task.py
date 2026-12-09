from flask_security import current_user
from marshmallow import ValidationError
from src.utils.security import get_user_permissions
from .models import Permission, Role, User


def validate_and_get_role_permissions(permission_ids):
    if not permission_ids:
        return []

    unique_ids = list(dict.fromkeys(permission_ids))
    perms = Permission.query.filter(Permission.id.in_(unique_ids)).all()
    if len(perms) != len(unique_ids):
        raise ValidationError('One or more permission IDs are invalid.')

    platform_perms = [p.name for p in perms if p.level == 'PLATFORM']

    if platform_perms:
        raise ValidationError(f"Custom roles cannot include PLATFORM permissions : {','.join(platform_perms)}")

    if current_user.is_authenticated and not current_user.has_role('company_admin'):
        caller_perms = get_user_permissions()
        unauthorized = [p.name for p in perms if p.name not in caller_perms]
        if unauthorized:
            raise ValidationError(f"Cannot grant permissions you do not hold: {','.join(unauthorized)}")
    return perms


def validate_and_get_assignable_role(role_id):
    role = Role.query.get(role_id)
    if not role:
        raise ValidationError('Invalid role_id.')
    
    if role.name == 'super_admin':
        raise ValidationError('Cannot assign super_admin role.')
    
    if role.company_id is not None and role.company_id != current_user.company_id:
        raise ValidationError('Role does not belong to your company.')
    
    if role.name == 'company_admin' and not current_user.has_role('company_admin'):
        raise ValidationError('Only Company Admin can assign company_admin role.')
    
    if current_user.is_authenticated and not current_user.has_role('company_admin'):
        caller_perms = get_user_permissions()
        role_perms = {p.name for p in role.permissions}
        if not role_perms.issubset(caller_perms):
            raise ValidationError('Cannot assign a role with permissions you do not hold.')
        
    return role


def validate_manager_id(manager_id, target_user_id=None):
    if not manager_id:
        return None

    if target_user_id and str(manager_id) == str(target_user_id):
        raise ValidationError('A user cannot be their own manager.')

    manager = User.query.get(manager_id)
    if not manager:
        raise ValidationError('Invalid manager_id.')

    if manager.company_id != current_user.company_id:
        raise ValidationError('Manager must belong to the same company.')

    return manager.id