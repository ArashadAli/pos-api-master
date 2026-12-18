from flask_security import current_user
from marshmallow import ValidationError

from src.store.models import Store, UserStore
from src.utils.security import get_user_scope


def validate_and_get_rider_stores(store_ids):
    scope = get_user_scope()
    unique_ids = list(dict.fromkeys(store_ids or []))

    if not unique_ids:
        if scope == 'STORE':
            raise ValidationError('Store-scoped users must assign at least one of their stores to a rider.', field_names=['store_ids'])
        return []

    qs = Store.query.filter(Store.id.in_(unique_ids), Store.company_id == current_user.company_id)
    if scope == 'STORE':
        qs = qs.join(UserStore, Store.id == UserStore.store_id).filter(UserStore.user_id == current_user.id)

    stores = qs.all()
    if len(stores) != len(unique_ids):
        msg = ('One or more selected stores are not assigned to you.' if scope == 'STORE' else 'One or more selected stores do not belong to your company.')
        raise ValidationError(msg, field_names=['store_ids'])

    return stores
