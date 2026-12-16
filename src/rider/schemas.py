from marshmallow import post_load, pre_load, validate
from src import ma, BaseSchema
from .models import Rider, RiderStore
from .task import validate_and_get_rider_stores


class RiderSchema(BaseSchema):
    class Meta:
        model = Rider
        exclude = ('company', 'creator', 'user_id')

    id = ma.String(dump_only=True)
    company_id = ma.String(dump_only=True)
    name = ma.String(
        required=True,
        validate=validate.Length(min=1, max=80, error='Rider name must be between 1 and 80 characters')
    )
    mobile_number = ma.String(
        required=True,
        validate=validate.Length(min=7, max=20, error='Mobile number must be between 7 and 20 characters')
    )
    email = ma.Email(allow_none=True)
    category = ma.String(
        required=True,
        validate=validate.OneOf(['OPEN', 'STORE_LINKED'], error='Category must be OPEN or STORE_LINKED')
    )
    vehicle_type = ma.String(
        allow_none=True,
        validate=validate.Length(max=30, error='Vehicle type must be at most 30 characters')
    )
    vehicle_number = ma.String(
        allow_none=True,
        validate=validate.Length(max=30, error='Vehicle number must be at most 30 characters')
    )
    is_active = ma.Boolean()
    created_by = ma.String(dump_only=True)
    created_on = ma.DateTime(dump_only=True)
    updated_on = ma.DateTime(dump_only=True)

    stores = ma.Nested(
        'StoreSchema',
        many=True,
        dump_only=True,
        only=('id', 'name', 'code', 'is_active')
    )
    store_ids = ma.List(ma.String(), load_only=True)

    @pre_load
    def clean_inputs(self, data):
        if isinstance(data, dict):
            if isinstance(data.get('name'), str):
                data['name'] = data['name'].strip()
            if isinstance(data.get('mobile_number'), str):
                data['mobile_number'] = data['mobile_number'].strip()
            if isinstance(data.get('category'), str):
                data['category'] = data['category'].strip().upper()
            if 'email' in data and isinstance(data['email'], str):
                cleaned = data['email'].strip().lower()
                data['email'] = cleaned if cleaned else None
            if 'vehicle_type' in data and isinstance(data['vehicle_type'], str):
                cleaned = data['vehicle_type'].strip().lower()
                data['vehicle_type'] = cleaned if cleaned else None
            if 'vehicle_number' in data and isinstance(data['vehicle_number'], str):
                cleaned = data['vehicle_number'].strip().upper()
                data['vehicle_number'] = cleaned if cleaned else None
        return data

    @post_load
    def make_instance(self, data, **kwargs):
        is_create = self.instance is None
        has_store_ids = 'store_ids' in data
        store_ids = data.pop('store_ids', None)
        has_category = 'category' in data

        assigned_stores = None
        if is_create or has_category or has_store_ids:
            effective_category = data.get('category') or (self.instance.category if self.instance else None)
            existing_stores = list(self.instance.stores) if self.instance else []
            assigned_stores = validate_and_get_rider_stores(
                effective_category,
                store_ids if has_store_ids else None,
                existing_stores=existing_stores,
                is_create=is_create
            )

        rider = super(RiderSchema, self).make_instance(data, **kwargs)
        if assigned_stores is not None:
            rider.stores = assigned_stores
        return rider


class RiderStoreSchema(BaseSchema):
    class Meta:
        model = RiderStore
        exclude = ('created_on', 'updated_on')

    id = ma.String(dump_only=True)
    rider_id = ma.String(required=True)
    store_id = ma.String(required=True)
    rider = ma.Nested('RiderSchema', many=False, dump_only=True, only=('id', 'name', 'mobile_number', 'category', 'is_active'))
    store = ma.Nested('StoreSchema', many=False, dump_only=True, only=('id', 'name', 'code', 'is_active'))
