import calendar
import re
import secrets
from datetime import datetime
from flask import request, jsonify, make_response
from flask_restful import Resource
from flask_security import auth_token_required, roles_accepted, current_user
from flask_security.utils import encrypt_password
from sqlalchemy import extract, func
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


CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def generate_company_code(company_name):
    words = re.findall(r'[A-Za-z0-9]+', company_name or '')
    initials = ''.join(word[0].upper() for word in words)[:10] or 'C'
    date_part = datetime.utcnow().strftime('%d%y')

    while True:
        suffix = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(4))
        candidate = f"{initials}{date_part}-{suffix}"
        if not Company.query.filter_by(code=candidate).first():
            return candidate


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
        for key in ('name', 'address', 'admin_name', 'admin_email', 'admin_mobile'):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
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

        if User.query.filter(func.lower(User.email) == payload['admin_email']).first():
            msg = f"User with email '{payload['admin_email']}' already exists"
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        if User.query.filter(User.mobile_number == payload['admin_mobile']).first():
            msg = f"User with mobile number '{payload['admin_mobile']}' already exists"
            record_log('company', 'CREATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', payload=raw_payload, level='PLATFORM')
            return make_response(jsonify({'error': True, 'message': msg}), 400)

        try:
            generated_code = generate_company_code(payload['name'])
            company = Company(
                name=payload['name'],
                code=generated_code,
                address=payload['address'],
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


class CompanyStatsResource(Resource):
    method_decorators = [roles_accepted('super_admin'), active_tenant_required, auth_token_required]

    def get(self):
        now = datetime.utcnow()
        current_year = now.year
        current_month = now.month

        raw_year = request.args.get('year')
        try:
            selected_year = int(raw_year) if raw_year else current_year
        except (TypeError, ValueError):
            return make_response(jsonify({'error': True, 'message': 'Invalid year parameter'}), 400)

        if selected_year > current_year:
            selected_year = current_year

        min_created = db.session.query(func.min(Company.created_on)).scalar()
        start_year = min(min_created.year, current_year) if min_created else current_year
        available_years = list(range(start_year, current_year + 1))

        total = db.session.query(func.count(Company.id)).scalar() or 0
        active = db.session.query(func.count(Company.id)).filter(Company.status == 'ACTIVE').scalar() or 0
        inactive = total - active

        current_month_count = (
            db.session.query(func.count(Company.id))
            .filter(
                extract('year', Company.created_on) == current_year,
                extract('month', Company.created_on) == current_month
            )
            .scalar() or 0
        )

        month_rows = (
            db.session.query(
                extract('month', Company.created_on).label('month'),
                func.count(Company.id).label('count')
            )
            .filter(extract('year', Company.created_on) == selected_year)
            .group_by(extract('month', Company.created_on))
            .all()
        )
        month_map = {int(row.month): int(row.count) for row in month_rows}
        monthly_trend = [
            {
                'month': m,
                'label': calendar.month_abbr[m],
                'count': month_map.get(m, 0)
            }
            for m in range(1, 13)
        ]

        return make_response(jsonify({
            'success': True,
            'data': {
                'total': total,
                'active': active,
                'inactive': inactive,
                'current_month': {
                    'label': calendar.month_abbr[current_month],
                    'month': current_month,
                    'year': current_year,
                    'count': current_month_count,
                },
                'selected_year': selected_year,
                'available_years': available_years,
                'monthly_trend': monthly_trend,
            }
        }), 200)


api.add_resource(CompanyStatsResource, '/companies/stats', endpoint='company_stats')
api.add_resource(CompanyStatusResource, '/companies/<string:slug>/status', endpoint='company_status')
