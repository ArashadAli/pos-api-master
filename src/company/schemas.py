from marshmallow import validate
from src import ma, BaseSchema
from .models import Company


class CompanySchema(BaseSchema):
    class Meta:
        model = Company
        exclude = ('creator', 'users')

    id = ma.String(dump_only=True)
    name = ma.String(required=True, validate=validate.Length(min=1, max=120))
    code = ma.String(dump_only=True)
    address = ma.String(required=True, validate=validate.Length(min=1))
    status = ma.String(dump_only=True)
    created_by = ma.String(dump_only=True)
    created_on = ma.DateTime(dump_only=True)
    updated_on = ma.DateTime(dump_only=True)


class CompanyOnboardSchema(ma.Schema):
    name = ma.String(required=True, validate=validate.Length(min=1, max=120))
    address = ma.String(required=True, validate=validate.Length(min=1))

    admin_name = ma.String(required=True, validate=validate.Length(min=1, max=55))
    admin_email = ma.Email(required=True)
    admin_mobile = ma.String(required=True, validate=validate.Length(min=7, max=20))
    admin_password = ma.String(required=True, validate=validate.Length(min=6, max=128))


class CompanyStatusSchema(ma.Schema):
    status = ma.String(
        required=True,
        validate=validate.OneOf(['ACTIVE', 'INACTIVE'], error='Status must be ACTIVE or INACTIVE')
    )
