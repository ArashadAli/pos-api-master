from flask import request
from flask_security import current_user
from sqlalchemy import false, or_

from src.utils import ModelResource, AssociationModelResource, operators as ops
from src.utils.security import has_permission, get_user_scope
from src.store.models import Store, UserStore
from src.user.models import User
from .models import Rider, RiderStore
from .schemas import RiderSchema, RiderStoreSchema


class RiderResource(ModelResource):
    model = Rider
    schema = RiderSchema

    auth_required = True

    filters = {
        'name': [ops.Equal, ops.Contains],
        'mobile_number': [ops.Equal, ops.Contains],
        'vehicle_type': [ops.Equal, ops.Contains],
        'is_active': [ops.Boolean],
        'id': [ops.Equal],
    }

    order_by = ['name', 'mobile_number', 'vehicle_type', 'is_active', 'created_on', 'id']

    def has_read_permission(self, qs):
        if has_permission('view_rider'):
            qs = qs.filter(Rider.company_id == current_user.company_id)
            if get_user_scope() == 'STORE':
                # Store-scoped users see company-wide open riders (no stores) + riders linked to their stores
                qs = qs.filter(
                    or_(
                        ~Rider.stores.any(),
                        Rider.stores.any(Store.users.any(User.id == current_user.id))
                    )
                )
            return qs
        return qs.filter(false())

    def has_add_permission(self, objects):
        if has_permission('add_rider'):
            for obj in objects:
                obj.company_id = current_user.company_id
                obj.created_by = current_user.id
            return True
        return False

    def has_change_permission(self, obj):
        if obj.company_id == current_user.company_id:
           
            # only block store-scoped users from editing open (company-wide) riders.
            if get_user_scope() == 'STORE' and not obj.stores:
                return False

            payload = request.get_json(silent=True) or {}
            if set(payload.keys()) == {'is_active'}:
                return has_permission('change_rider_status')

            if 'is_active' in payload and not has_permission('change_rider_status'):
                return False

            return has_permission('change_rider')
        return False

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
        if has_permission('view_rider') or has_permission('map_rider_store'):
            qs = qs.join(Store, RiderStore.store_id == Store.id).filter(Store.company_id == current_user.company_id)
            if get_user_scope() == 'STORE':
                qs = qs.join(UserStore, RiderStore.store_id == UserStore.store_id).filter(
                    UserStore.user_id == current_user.id
                )
            return qs
        return qs.filter(false())

    def has_add_permission(self, obj, data):
        if has_permission('map_rider_store'):
            rider_id = data.get('rider_id')
            store_id = data.get('store_id')
            # Store-scoped users can only map riders to stores they are assigned to
            if get_user_scope() == 'STORE' and not UserStore.query.with_entities(UserStore.id).filter_by(
                user_id=current_user.id, store_id=store_id
            ).first():
                return False

            rider_company = Rider.query.with_entities(Rider.company_id).filter(Rider.id == rider_id).scalar()
            store_company = Store.query.with_entities(Store.company_id).filter(Store.id == store_id).scalar()
            return rider_company == current_user.company_id and store_company == current_user.company_id
        return False

    def has_delete_permission(self, obj, data):
        if has_permission('map_rider_store'):
            if get_user_scope() == 'STORE':
                # Store-scoped users can only unmap from their own stores
                if not UserStore.query.with_entities(UserStore.id).filter_by(
                    user_id=current_user.id, store_id=obj.store_id
                ).first():
                    return False
                # Prevent store-scoped users from unlinking a rider's last store (which would turn it into an open rider)
                if RiderStore.query.filter_by(rider_id=obj.rider_id).count() <= 1:
                    return False

            rider_company = Rider.query.with_entities(Rider.company_id).filter(Rider.id == obj.rider_id).scalar()
            store_company = Store.query.with_entities(Store.company_id).filter(Store.id == obj.store_id).scalar()
            return rider_company == current_user.company_id and store_company == current_user.company_id
        return False

    def has_change_permission(self, obj, data):
        return False
