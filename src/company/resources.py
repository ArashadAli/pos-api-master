from flask import request
from flask_security import current_user
from sqlalchemy import false, func
from sqlalchemy.exc import IntegrityError, OperationalError
from .task import *

from src import db
from src.audit import record_log
from src.utils import ModelResource, operators as ops
from .models import Company
from .schemas import CompanySchema


class CompanyResource(ModelResource):
    model = Company
    schema = CompanySchema

    auth_required = True
    roles_accepted = ('super_admin',)
    obj_only = None
    obj_exclude = ()


    filters = {
        'name': [ops.Equal, ops.Contains],
        'code': [ops.Equal, ops.Contains],
        'status': [ops.Boolean],
        'id': [ops.Equal],
        'year': [ops.Equal]
    }

    order_by = ['name', 'code', 'status', 'created_on', 'id']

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
            obj.created_by = current_user.id
            admin_data = getattr(obj, '_admin_data', None)
            if admin_data:
                attach_company_admin(obj, admin_data, created_by=current_user.id)
                # admin_user = attach_company_admin(obj, admin_data, created_by=current_user.id)
                # print("Admin user : ", admin_user.email)
        return True

    def before_object_save(self, data):
        for obj in data:
            if isinstance(obj.get('name'), str):
                obj['name'] = obj['name'].strip()
            if isinstance(obj.get('address'), str):
                obj['address'] = obj['address'].strip()
            obj['code'] = generate_company_code(obj.get('name'))
        return data