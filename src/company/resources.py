from flask_security import current_user
from sqlalchemy import false

from src.utils import ModelResource, operators as ops
from .models import Company
from .schemas import CompanySchema
from .task import generate_company_code, create_company_admin


class CompanyResource(ModelResource):
    model = Company
    schema = CompanySchema

    auth_required = True
    roles_accepted = ('super_admin',)

    filters = {
        'name': [ops.Equal, ops.Contains],
        'code': [ops.Equal, ops.Contains],
        'is_active': [ops.Boolean],
        'id': [ops.Equal],
    }

    order_by = ['name', 'code', 'is_active', 'created_on', 'id', 'address']

    def has_read_permission(self, qs):
        if current_user.has_role('super_admin'):
            return qs
        return qs.filter(false())

    def has_change_permission(self, obj):
        return current_user.has_role('super_admin')

    def has_delete_permission(self, obj):
        return False

    def has_add_permission(self, objects):
        if not current_user.has_role('super_admin'):
            return False
        for obj in objects:
            obj.code = generate_company_code(obj.name)
            obj.created_by = current_user.id
            admin_data = getattr(obj, '_admin_data', None)
            if admin_data:
                create_company_admin(obj, admin_data, created_by=current_user.id)
        return True

    def before_object_save(self, data):
        for obj in data:
            if isinstance(obj.get('name'), str):
                obj['name'] = obj['name'].strip()
            if isinstance(obj.get('address'), str):
                obj['address'] = obj['address'].strip()
        return data