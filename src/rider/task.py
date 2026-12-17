from flask_security import current_user
from marshmallow import ValidationError

from src.store.models import Store
from src.utils.security import get_user_scope, get_user_store_ids


def validate_and_get_rider_stores(store_ids):
    scope = get_user_scope()
    unique_ids = list(dict.fromkeys(store_ids or []))

    if not unique_ids:
        if scope == 'STORE':
            raise ValidationError('Store-scoped users must assign at least one of their stores to a rider.',field_names=['store_ids'])
        return []

    if scope == 'STORE':
        allowed_ids = set(get_user_store_ids())
        if not set(unique_ids).issubset(allowed_ids):
            raise ValidationError('You can only assign riders to your own assigned stores.',field_names=['store_ids'])

    stores = Store.query.filter(Store.id.in_(unique_ids),Store.company_id == current_user.company_id).all()

    if len(stores) != len(unique_ids):
        raise ValidationError('One or more selected stores do not belong to your company.',field_names=['store_ids'])

    return stores
