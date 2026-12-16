from marshmallow import validate
from src import ma, BaseSchema
from .models import Company


class CompanySchema(BaseSchema):
    class Meta:
        model = Company
        exclude = ('creator', 'stores', 'riders')

    id = ma.String(dump_only=True)
    name = ma.String(required=True, validate=validate.Length(min=1, max=120))
    code = ma.String(dump_only=True)
    address = ma.String(required=True, validate=validate.Length(min=1))
    is_active = ma.Boolean()
    created_by = ma.String(dump_only=True)
    created_on = ma.DateTime(dump_only=True)
    updated_on = ma.DateTime(dump_only=True)

    users = ma.Nested(
        'UserSchema',
        many=True,
        load_only=True,
        required=True,
        only=('name', 'email', 'mobile_number', 'password'),
        validate=validate.Length(min=1, error='At least one company admin user is required')
    )
