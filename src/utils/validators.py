import phonenumbers
from marshmallow import ValidationError


def normalize_phone_number(value):
    if not isinstance(value, str):
        return value
    cleaned = value.strip()
    if not cleaned:
        return cleaned
    try:
        parsed = phonenumbers.parse(cleaned, None)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        pass
    return cleaned


def validate_phone_number(value):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError('Phone number is required.')

    cleaned = value.strip()
    if not cleaned.startswith('+'):
        raise ValidationError('Phone number must include country code (e.g. +919876543210).')

    try:
        parsed = phonenumbers.parse(cleaned, None)
    except phonenumbers.NumberParseException:
        raise ValidationError('Enter a valid phone number with country code.')

    if not phonenumbers.is_valid_number(parsed):
        raise ValidationError('Enter a valid phone number for the selected country code.')
