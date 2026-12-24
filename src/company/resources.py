from flask_security import current_user
from sqlalchemy import false

from src.utils import ModelResource, operators as ops
from .models import Company
from .schemas import CompanySchema
from .task import generate_company_code, prepare_company_admins


class CompanyResource(ModelResource):
    model = Company
    schema = CompanySchema

    auth_required = True
    roles_accepted = ('super_admin',)

    filters = {
        'name': [ops.Equal, ops.Contains],
        'code': [ops.Equal, ops.Contains],
        'city': [ops.Equal, ops.Contains],
        'pincode': [ops.Equal, ops.Contains],
        'is_active': [ops.Boolean],
        'id': [ops.Equal],
    }

    order_by = ['name', 'code', 'city', 'is_active', 'created_on', 'id', 'address']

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
            prepare_company_admins(obj, created_by=current_user.id)
        return True

    def before_object_save(self, data):
        for obj in data:
            for key in ('name', 'address', 'city', 'pincode'):
                if isinstance(obj.get(key), str):
                    obj[key] = obj[key].strip()
        return data