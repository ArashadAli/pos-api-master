from flask_security import current_user
from marshmallow import ValidationError

from src.store.models import Store
from src.utils.security import get_user_scope, get_user_store_ids


def validate_and_get_rider_stores(category, store_ids, existing_stores=None, is_create=True):
    if not current_user.company_id:
        raise ValidationError('Company context is required to manage riders.')

    scope = get_user_scope()

    if category == 'OPEN':
        if scope == 'STORE':
            raise ValidationError('Store-scoped users can only create or manage STORE_LINKED riders.',field_names=['category'])
        if store_ids:
            raise ValidationError('OPEN riders cannot be linked to specific stores.',field_names=['store_ids'])
        return []

    if category == 'STORE_LINKED':
        if store_ids is None:
            if is_create or not existing_stores:
                raise ValidationError('STORE_LINKED riders must be assigned to at least one store.',field_names=['store_ids'])
            return None

        unique_ids = list(dict.fromkeys(store_ids))
        if not unique_ids:
            raise ValidationError('STORE_LINKED riders must be assigned to at least one store.',field_names=['store_ids'])

        if scope == 'STORE':
            allowed_ids = set(get_user_store_ids())
            if not set(unique_ids).issubset(allowed_ids):
                raise ValidationError('You can only assign riders to your own assigned stores.',field_names=['store_ids'])

        stores = Store.query.filter(Store.id.in_(unique_ids),Store.company_id == current_user.company_id).all()

        if len(stores) != len(unique_ids):
            raise ValidationError('One or more selected stores do not belong to your company.',field_names=['store_ids'])

        return stores

    raise ValidationError('Category must be OPEN or STORE_LINKED.', field_names=['category'])
