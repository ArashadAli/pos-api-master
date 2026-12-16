import os
import re
import secrets
from datetime import datetime
import requests
from flask_security import current_user
from marshmallow import ValidationError

from .models import Store

CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def generate_store_code(store_name):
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


GEOAPIFY_AUTOCOMPLETE_URL = 'https://api.geoapify.com/v1/geocode/autocomplete'


def search_address_suggestions(query):
    cleaned = (query or '').strip()
    if len(cleaned) < 3:
        return []

    api_key = os.environ.get('GEOAPIFY_API_KEY', '').strip()
    if not api_key:
        return []

    try:
        resp = requests.get(
            GEOAPIFY_AUTOCOMPLETE_URL,
            params={
                'text': cleaned,
                'filter': 'countrycode:in',
                'limit':  10,
                'apiKey': api_key,
            },
            timeout=5,
        )
        if resp.status_code != 200:
            return []
        payload = resp.json() or {}
    except requests.RequestException:
        return []

    suggestions = []
    for feature in payload.get('features', []):
        props = feature.get('properties') or {}
        formatted = (props.get('formatted') or '').strip()
        if not formatted:
            continue

        city = (
            props.get('city')
            or props.get('town')
            or props.get('village')
            or props.get('suburb')
            or props.get('state_district')
            or props.get('county')
            or ''
        ).strip()

        raw_postcode = str(props.get('postcode') or '')
        pincode_digits = ''.join(ch for ch in raw_postcode if ch.isdigit())[:6]

        suggestions.append({
            'full_address': formatted,
            'city': city,
            'pincode': pincode_digits,
            'state': (props.get('state') or '').strip(),
        })

    return suggestions
