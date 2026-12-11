from marshmallow import post_load, validate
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
    is_active = ma.Boolean()
    created_by = ma.String(dump_only=True)
    created_on = ma.DateTime(dump_only=True)
    updated_on = ma.DateTime(dump_only=True)

    # Company Onboarding (load-only, validated on POST, optional on PATCH partial=True)
    admin_name = ma.String(load_only=True, required=True, validate=validate.Length(min=1, max=55))
    admin_email = ma.Email(load_only=True, required=True)
    admin_mobile = ma.String(load_only=True, required=True, validate=validate.Length(min=7, max=20))
    admin_password = ma.String(load_only=True, required=True, validate=validate.Length(min=6, max=128))

    

    @post_load
    def make_instance(self, data, **kwargs):
        admin_data = {
            k: data.pop(k)
            for k in ('admin_name', 'admin_email', 'admin_mobile', 'admin_password')
            if k in data
        }
        company = super(CompanySchema, self).make_instance(data, **kwargs)
        if admin_data:
            company._admin_data = admin_data
        return company
