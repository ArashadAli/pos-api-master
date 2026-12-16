from flask import request
from flask_security import current_user
from sqlalchemy import false, or_

from src.utils import ModelResource, AssociationModelResource, operators as ops
from src.utils.security import has_permission, get_user_scope, get_user_store_ids
from src.store.models import Store
from .models import Rider, RiderStore
from .schemas import RiderSchema, RiderStoreSchema


class RiderResource(ModelResource):
    model = Rider
    schema = RiderSchema

    auth_required = True

    filters = {
        'name': [ops.Equal, ops.Contains],
        'mobile_number': [ops.Equal, ops.Contains],
        'category': [ops.Equal],
        'vehicle_type': [ops.Equal, ops.Contains],
        'is_active': [ops.Boolean],
        'id': [ops.Equal],
    }

    order_by = ['name', 'mobile_number', 'category', 'vehicle_type', 'is_active', 'created_on', 'id']

    def has_read_permission(self, qs):
        if not (current_user.company_id and has_permission('view_rider')):
            return qs.filter(false())

        qs = qs.filter(Rider.company_id == current_user.company_id)
        if get_user_scope() == 'STORE':
            store_ids = get_user_store_ids()
            if store_ids:
                qs = qs.filter(
                    or_(
                        Rider.category == 'OPEN',
                        (Rider.category == 'STORE_LINKED') & Rider.stores.any(Store.id.in_(store_ids))
                    )
                )
            else:
                qs = qs.filter(Rider.category == 'OPEN')
        return qs

    def has_add_permission(self, objects):
        if not (current_user.company_id and has_permission('add_rider')):
            return False

        for obj in objects:
            obj.company_id = current_user.company_id
            obj.created_by = current_user.id
        return True

    def has_change_permission(self, obj):
        if not (current_user.company_id and obj.company_id == current_user.company_id):
            return False

        if get_user_scope() == 'STORE':
            if obj.category == 'OPEN':
                return False
            allowed_store_ids = set(get_user_store_ids())
            rider_store_ids = {s.id for s in (obj.stores or [])}
            if not (rider_store_ids and rider_store_ids.intersection(allowed_store_ids)):
                return False

        payload = request.get_json(silent=True) or {}
        if set(payload.keys()) == {'is_active'}:
            return has_permission('change_rider_status')

        if 'is_active' in payload and not has_permission('change_rider_status'):
            return False

        return has_permission('change_rider')

    def has_delete_permission(self, obj):
        return False

    def before_object_save(self, data):
        return data


class RiderStoreResource(AssociationModelResource):
    model = RiderStore
    schema = RiderStoreSchema

    auth_required = True

    filters = {
        'rider_id': [ops.Equal],
        'store_id': [ops.Equal],
        'id': [ops.Equal],
    }

    order_by = ['created_on', 'id']

    def has_read_permission(self, qs):
        if not current_user.company_id:
            return qs.filter(false())
        if not (has_permission('view_rider') or has_permission('map_rider_store')):
            return qs.filter(false())

        qs = qs.join(Store, RiderStore.store_id == Store.id).filter(Store.company_id == current_user.company_id)
        if get_user_scope() == 'STORE':
            store_ids = get_user_store_ids()
            if not store_ids:
                return qs.filter(false())
            qs = qs.filter(RiderStore.store_id.in_(store_ids))
        return qs

    def has_add_permission(self, obj, data):
        if not (current_user.company_id and has_permission('map_rider_store')):
            return False

        rider_id = data.get('rider_id')
        store_id = data.get('store_id')
        if get_user_scope() == 'STORE' and store_id not in get_user_store_ids():
            return False

        rider = Rider.query.filter_by(id=rider_id, company_id=current_user.company_id).first()
        if not rider or rider.category != 'STORE_LINKED':
            return False

        store_company = Store.query.with_entities(Store.company_id).filter(Store.id == store_id).scalar()
        return store_company == current_user.company_id

    def has_delete_permission(self, obj, data):
        if not (current_user.company_id and has_permission('map_rider_store')):
            return False

        if get_user_scope() == 'STORE' and obj.store_id not in get_user_store_ids():
            return False

        rider = Rider.query.filter_by(id=obj.rider_id, company_id=current_user.company_id).first()
        if not rider or len(rider.stores or []) <= 1:
            return False

        store_company = Store.query.with_entities(Store.company_id).filter(Store.id == obj.store_id).scalar()
        return store_company == current_user.company_id

    def has_change_permission(self, obj, data):
        return False
