from datetime import datetime
from flask import request, jsonify, make_response
from flask_restful import Resource
from flask_security import auth_token_required, roles_accepted, current_user
from flask_security.utils import encrypt_password
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from src import BaseView, api, db
from src.audit import record_log
from src.utils.methods import List, Fetch, Create, Update
from src.utils.security import active_tenant_required
from src.user.models import User, Role
from src.user.schemas import UserSchema
from .models import Company
from .resources import CompanyResource
from .schemas import CompanySchema, CompanyOnboardSchema, CompanyStatusSchema


@api.register(url='/companies')
class CompanyView(BaseView):
    api_methods = [List, Fetch, Create, Update]

    @classmethod
    def get_resource(cls):
        return CompanyResource

    def post(self):
        raw_payload = request.get_json(silent=True)
        if not isinstance(raw_payload, dict):
            msg = 'Invalid JSON request body'
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='SCHEMA_VALIDATION', level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        cleaned = dict(raw_payload)
        for key in ('name', 'code', 'admin_name', 'admin_email', 'admin_mobile'):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
        if isinstance(cleaned.get('code'), str):
            cleaned['code'] = cleaned['code'].lower()
        if isinstance(cleaned.get('admin_email'), str):
            cleaned['admin_email'] = cleaned['admin_email'].lower()

        payload, errors = CompanyOnboardSchema().load(cleaned)
        if errors:
            record_log(
                'company', 'CREATE_COMPANY', 'FAILED', 400, str(errors),
                failure_stage='SCHEMA_VALIDATION', payload=raw_payload, level='PLATFORM'
            )
            return make_response(jsonify({'error': True, 'message': errors}), 400)

        if Company.query.filter(func.lower(Company.name) == payload['name'].lower()).first():
            msg = f"Company with name '{payload['name']}' already exists"
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        if Company.query.filter(func.lower(Company.code) == payload['code']).first():
            msg = f"Company with code '{payload['code']}' already exists"
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        if User.query.filter(func.lower(User.email) == payload['admin_email']).first():
            msg = f"User with email '{payload['admin_email']}' already exists"
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        if User.query.filter(User.mobile_number == payload['admin_mobile']).first():
            msg = f"User with mobile number '{payload['admin_mobile']}' already exists"
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        try:
            company = Company(
                name=payload['name'],
                code=payload['code'],
                address=payload.get('address'),
                status='ACTIVE',
                created_by=current_user.id
            )
            db.session.add(company)
            db.session.flush()

            company_admin_role = Role.query.filter_by(name='company_admin').first()
            if company_admin_role is None:
                company_admin_role = Role(name='company_admin', description='Company Admin')
                db.session.add(company_admin_role)
                db.session.flush()

            admin_user = User(
                email=payload['admin_email'],
                name=payload['admin_name'],
                mobile_number=payload['admin_mobile'],
                password=encrypt_password(payload['admin_password']),
                active=True,
                confirmed_at=datetime.utcnow(),
                company_id=company.id,
                created_by=current_user.id
            )
            admin_user.roles.append(company_admin_role)
            db.session.add(admin_user)

            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            record_log(
                'company', 'CREATE_COMPANY', 'FAILED', 400,
                f"Database error during onboarding (rolled back): {exc.__class__.__name__}",
                failure_stage='DATABASE', payload=raw_payload, level='PLATFORM'
            )
            return make_response(
                jsonify({'error': True, 'message': 'Failed to onboard company; transaction rolled back'}),
                400
            )

        record_log(
            'company', 'CREATE_COMPANY', 'SUCCESS', 201,
            f"Company '{company.name}' ({company.code}) and Company Admin '{admin_user.email}' created",
            entity_id=company.id, payload=raw_payload, level='PLATFORM'
        )

        return make_response(jsonify({
            'success': True,
            'message': 'Company and Company Admin created successfully',
            'data': {
                'company': CompanySchema().dump(company).data,
                'company_admin': UserSchema().dump(admin_user).data
            }
        }), 201)


class CompanyStatusResource(Resource):
    method_decorators = [roles_accepted('super_admin'), active_tenant_required, auth_token_required]

    def patch(self, slug):
        raw_payload = request.get_json(silent=True) or {}
        company = Company.query.get(slug)
        if not company:
            msg = 'Company not found'
            record_log('company', 'CHANGE_COMPANY_STATUS', 'FAILED', 404, msg, failure_stage='NOT_FOUND', entity_id=slug, payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 404)

        payload, errors = CompanyStatusSchema().load(raw_payload)
        if errors:
            record_log('company', 'CHANGE_COMPANY_STATUS', 'FAILED', 400, str(errors), failure_stage='SCHEMA_VALIDATION', entity_id=company.id, payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': errors}), 400)

        prev_status = company.status
        company.status = payload['status']
        try:
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            record_log(
                'company', 'CHANGE_COMPANY_STATUS', 'FAILED', 400,
                f"Database error updating status: {exc.__class__.__name__}",
                failure_stage='DATABASE', entity_id=company.id, payload=raw_payload, level='PLATFORM'
            )
            return make_response(jsonify({'error': True, 'message': 'Failed to update company status'}), 400)

        record_log(
            'company', 'CHANGE_COMPANY_STATUS', 'SUCCESS', 200,
            f"Company '{company.name}' status changed from {prev_status} to {company.status}",
            entity_id=company.id, payload=raw_payload, level='PLATFORM'
        )

        return make_response(jsonify({
            'success': True,
            'message': f"Company status updated to {company.status}",
            'data': CompanySchema().dump(company).data
        }), 200)


api.add_resource(CompanyStatusResource, '/companies/<string:slug>/status', endpoint='company_status')
