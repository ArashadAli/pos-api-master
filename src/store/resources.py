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
        if has_permission('view_store'):
            qs = qs.filter(Store.company_id == current_user.company_id)
            # qs.join(UserStore,Store.id==UserStore.store_id).join(User,UserStore.user_id==User.id).filter(User.company_id == current_user.company_id)
            if get_user_scope() == 'STORE':
                store_ids = get_user_store_ids()
                if not store_ids:
                    return qs.filter(false())
                qs = qs.filter(Store.id.in_(store_ids))
            return qs
        return qs.filter(false())

    def has_add_permission(self, objects):

        if has_permission('add_store'):
            for obj in objects:
                obj.company_id = current_user.company_id
                obj.code = generate_store_code(obj.name)
                obj.created_by = current_user.id
                if get_user_scope() == 'STORE':
                    obj.users.append(current_user)
            return True
        
        return False

    def has_change_permission(self, obj):
        if obj.company_id == current_user.company_id:
            if get_user_scope() == 'STORE' and obj.id not in get_user_store_ids():
                return False
            return has_permission('change_store')
        return False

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
        if has_permission('view_store') or has_permission('view_user'):
            qs = qs.join(Store, UserStore.store_id == Store.id).filter(Store.company_id == current_user.company_id)
            if get_user_scope() == 'STORE':
                store_ids = get_user_store_ids()
                if not store_ids:
                    return qs.filter(false())
                qs = qs.filter(UserStore.store_id.in_(store_ids))
            return qs
        return qs.filter(false())

    def has_add_permission(self, obj, data):
        if has_permission('assign_store_user'):
            user_id = data.get('user_id')
            store_id = data.get('store_id')
            if get_user_scope() == 'STORE' and store_id not in get_user_store_ids():
                return False

            user_company = User.query.with_entities(User.company_id).filter(User.id == user_id).scalar()
            store_company = Store.query.with_entities(Store.company_id).filter(Store.id == store_id).scalar()
            return user_company == current_user.company_id and store_company == current_user.company_id
        return False

    def has_delete_permission(self, obj, data):
        if has_permission('assign_store_user'):
            if get_user_scope() == 'STORE' and obj.store_id not in get_user_store_ids():
                return False

            user_company = User.query.with_entities(User.company_id).filter(User.id == obj.user_id).scalar()
            store_company = Store.query.with_entities(Store.company_id).filter(Store.id == obj.store_id).scalar()
            return user_company == current_user.company_id and store_company == current_user.company_id
        return False

    def has_change_permission(self, obj, data):
        return False
