from flask import request
from flask_security import current_user
from sqlalchemy import false

from src.utils import ModelResource, AssociationModelResource, operators as ops
from src.utils.security import has_permission, get_user_scope, get_user_store_ids
from src.user.models import User
from .models import Store, UserStore
from .schemas import StoreSchema, UserStoreSchema
from .task import generate_store_code


class StoreResource(ModelResource):
    model = Store
    schema = StoreSchema

    auth_required = True

    filters = {
        'name': [ops.Equal, ops.Contains],
        'code': [ops.Equal, ops.Contains],
        'category': [ops.Equal, ops.Contains],
        'city': [ops.Equal, ops.Contains],
        'pincode': [ops.Equal, ops.Contains],
        'contact_number': [ops.Equal, ops.Contains],
        'is_active': [ops.Boolean],
        'id': [ops.Equal],
    }

    order_by = ['name', 'code', 'category', 'city', 'is_active', 'created_on', 'id']

    def has_read_permission(self, qs):
        if not current_user.company_id:
            return qs.filter(false())
        if not (has_permission('view_store') or has_permission('add_user') or has_permission('change_user')):
            return qs.filter(false())

        qs = qs.filter(Store.company_id == current_user.company_id)
        if get_user_scope() == 'STORE':
            store_ids = get_user_store_ids()
            if not store_ids:
                return qs.filter(false())
            qs = qs.filter(Store.id.in_(store_ids))
        return qs

    def has_add_permission(self, objects):
        if not (current_user.company_id and has_permission('add_store') and get_user_scope() == 'COMPANY'):
            return False

        for obj in objects:
            obj.company_id = current_user.company_id
            obj.code = generate_store_code(obj.name)
            obj.created_by = current_user.id
        return True

    def has_change_permission(self, obj):
        if not (current_user.company_id and obj.company_id == current_user.company_id):
            return False

        if get_user_scope() == 'STORE' and obj.id not in get_user_store_ids():
            return False

        payload = request.get_json(silent=True) or {}
        if set(payload.keys()) == {'is_active'}:
            return has_permission('change_store_status')

        if 'is_active' in payload and not has_permission('change_store_status'):
            return False

        return has_permission('change_store')

    def has_delete_permission(self, obj):
        return False
    
    def before_object_save(self, data):
        return data


class UserStoreResource(AssociationModelResource):
    model = UserStore
    schema = UserStoreSchema

    auth_required = True

    filters = {
        'user_id': [ops.Equal],
        'store_id': [ops.Equal],
        'id': [ops.Equal],
    }

    order_by = ['created_on', 'id']

    def has_read_permission(self, qs):
        if not current_user.company_id:
            return qs.filter(false())
        if not (has_permission('view_store') or has_permission('assign_store_user') or has_permission('view_user')):
            return qs.filter(false())

        qs = qs.join(Store, UserStore.store_id == Store.id).filter(Store.company_id == current_user.company_id)
        if get_user_scope() == 'STORE':
            store_ids = get_user_store_ids()
            if not store_ids:
                return qs.filter(false())
            qs = qs.filter(UserStore.store_id.in_(store_ids))
        return qs

    def has_add_permission(self, obj, data):
        if not (current_user.company_id and has_permission('assign_store_user')):
            return False

        user_id = data.get('user_id')
        store_id = data.get('store_id')
        if get_user_scope() == 'STORE' and store_id not in get_user_store_ids():
            return False

        user_company = User.query.with_entities(User.company_id).filter(User.id == user_id).scalar()
        store_company = Store.query.with_entities(Store.company_id).filter(Store.id == store_id).scalar()
        return user_company == current_user.company_id and store_company == current_user.company_id

    def has_delete_permission(self, obj, data):
        if not (current_user.company_id and has_permission('assign_store_user')):
            return False

        if get_user_scope() == 'STORE' and obj.store_id not in get_user_store_ids():
            return False

        user_company = User.query.with_entities(User.company_id).filter(User.id == obj.user_id).scalar()
        store_company = Store.query.with_entities(Store.company_id).filter(Store.id == obj.store_id).scalar()
        return user_company == current_user.company_id and store_company == current_user.company_id

    def has_change_permission(self, obj, data):
        return False
