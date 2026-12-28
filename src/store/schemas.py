from marshmallow import pre_load, validate
from src import ma, BaseSchema
from src.utils.validators import normalize_phone_number, validate_phone_number
from .models import Store, UserStore


class StoreSchema(BaseSchema):
    class Meta:
        model = Store
        exclude = ('company', 'creator', 'riders')

    id = ma.String(dump_only=True)
    company_id = ma.String(dump_only=True)
    name = ma.String(
        required=True,
        validate=validate.Length(min=1, max=60, error='Store name must be between 1 and 60 characters')
    )
    category = ma.String(
        allow_none=True,
        validate=validate.Length(max=60, error='Store category must be at most 60 characters')
    )
    contact_number = ma.String(
        required=True,
        validate=validate_phone_number
    )
    email = ma.Email(allow_none=True)
    city = ma.String(
        required=True,
        validate=validate.Length(min=1, max=60, error='City must be between 1 and 60 characters')
    )
    pincode = ma.String(
        required=True,
        validate=validate.Regexp(r'^[0-9]{6}$', error='Pincode must be a 6-digit number')
    )
    full_address = ma.String(
        required=True,
        validate=validate.Length(min=1, error='Full address is required')
    )
    code = ma.String(dump_only=True)
    is_active = ma.Boolean()
    created_by = ma.String(dump_only=True)
    created_on = ma.DateTime(dump_only=True)
    updated_on = ma.DateTime(dump_only=True)

    users = ma.Nested(
        'UserSchema',
        many=True,
        dump_only=True,
        only=('id', 'name', 'email', 'active')
    )

    @pre_load
    def clean_inputs(self, data):
        if isinstance(data, dict):
            for key in ('name', 'city', 'pincode', 'full_address'):
                if isinstance(data.get(key), str):
                    data[key] = data[key].strip()
            if isinstance(data.get('contact_number'), str):
                data['contact_number'] = normalize_phone_number(data['contact_number'])
            if 'category' in data and isinstance(data['category'], str):
                cleaned_cat = data['category'].strip()
                data['category'] = cleaned_cat if cleaned_cat else None
            if 'email' in data and isinstance(data['email'], str):
                cleaned = data['email'].strip().lower()
                data['email'] = cleaned if cleaned else None
        return data


class UserStoreSchema(BaseSchema):
    class Meta:
        model = UserStore
        exclude = ('created_on', 'updated_on')

    id = ma.String(dump_only=True)
    user_id = ma.String(required=True)
    store_id = ma.String(required=True)
    user = ma.Nested('UserSchema', many=False, dump_only=True, only=('id', 'name', 'email', 'active'))
    store = ma.Nested('StoreSchema', many=False, dump_only=True, only=('id', 'name', 'code', 'is_active'))
