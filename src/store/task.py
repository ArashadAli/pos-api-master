import re
import secrets
from datetime import datetime
from flask_security import current_user
from marshmallow import ValidationError

from .models import Store

CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def generate_store_code(store_name, company_id):
    words = re.findall(r'[A-Za-z0-9]+', store_name or '')
    first_word = (words[0].upper() if words else 'STORE')[:25]
    date_part = datetime.utcnow().strftime('%Y-%m')

    while True:
        suffix = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(4))
        candidate = f"{date_part}-{suffix}-{first_word}"
        if not Store.query.filter_by(code=candidate).first():
            return candidate


def validate_and_get_assignable_stores(store_ids):
    if store_ids is None:
        return None

    if not current_user.company_id:
        raise ValidationError('Company context is required to assign stores.', field_names=['store_ids'])

    unique_ids = list(dict.fromkeys(store_ids))
    if not unique_ids:
        return []

    stores = Store.query.filter(
        Store.id.in_(unique_ids),
        Store.company_id == current_user.company_id
    ).all()

    if len(stores) != len(unique_ids):
        raise ValidationError('One or more selected stores do not belong to your company.', field_names=['store_ids'])

    return stores
