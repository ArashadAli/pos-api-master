from flask import request
from flask_security import current_user
from sqlalchemy import false, func
from sqlalchemy.exc import IntegrityError, OperationalError

from src import db
from src.audit import record_log
from src.utils import ModelResource, operators as ops
from .models import Company
from .schemas import CompanySchema


class CompanyResource(ModelResource):
    model = Company
    schema = CompanySchema

    auth_required = True
    roles_accepted = ('super_admin',)

    filters = {
        'name': [ops.Equal, ops.Contains],
        'code': [ops.Equal, ops.Contains],
        'status': [ops.Equal, ops.In],
        'id': [ops.Equal],
    }

    order_by = ['name', 'code', 'status', 'created_on', 'id']

    def has_read_permission(self, qs):
        if current_user.has_role('super_admin'):
            return qs
        return qs.filter(false())

    def has_change_permission(self, obj):
        return current_user.has_role('super_admin')

    def has_delete_permission(self, obj):
        return False

    def has_add_permission(self, objects):
        return current_user.has_role('super_admin')

    def patch_resource(self, obj):
        raw_payload = request.get_json(silent=True) or {}
        if not self.has_change_permission(obj):
            msg = 'Forbidden Permission Denied To Change Resource'
            record_log('company', 'UPDATE_COMPANY', 'FAILED', 403, msg, failure_stage='AUTH_OR_PERMISSION', entity_id=obj.id, payload=raw_payload, level='PLATFORM')
            return {'error': True, 'message': msg}, 403

        payload = dict(raw_payload)
        if 'name' in payload and isinstance(payload['name'], str):
            payload['name'] = payload['name'].strip()
            existing = Company.query.filter(
                func.lower(Company.name) == payload['name'].lower(),
                Company.id != obj.id
            ).first()
            if existing:
                msg = f"Company with name '{payload['name']}' already exists"
                record_log('company', 'UPDATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', entity_id=obj.id, payload=raw_payload, level='PLATFORM')
                return {'error': True, 'message': msg}, 400

        if 'code' in payload and isinstance(payload['code'], str):
            payload['code'] = payload['code'].strip().lower()
            existing = Company.query.filter(
                func.lower(Company.code) == payload['code'],
                Company.id != obj.id
            ).first()
            if existing:
                msg = f"Company with code '{payload['code']}' already exists"
                record_log('company', 'UPDATE_COMPANY', 'FAILED', 400, msg, failure_stage='BUSINESS_RULE', entity_id=obj.id, payload=raw_payload, level='PLATFORM')
                return {'error': True, 'message': msg}, 400

        obj, errors = self.schema(exclude=self.exclude_related_resource).load(payload, instance=obj, partial=True)
        if errors:
            db.session.rollback()
            record_log('company', 'UPDATE_COMPANY', 'FAILED', 400, str(errors), failure_stage='SCHEMA_VALIDATION', entity_id=obj.id, payload=raw_payload, level='PLATFORM')
            return {'error': True, 'message': str(errors)}, 400

        try:
            db.session.commit()
        except (IntegrityError, OperationalError) as exc:
            db.session.rollback()
            record_log(
                'company', 'UPDATE_COMPANY', 'FAILED', 400,
                f"Database error updating company: {exc.__class__.__name__}",
                failure_stage='DATABASE', entity_id=obj.id, payload=raw_payload, level='PLATFORM'
            )
            return {'error': True, 'message': 'Duplicate or invalid company details'}, 400

        record_log(
            'company', 'UPDATE_COMPANY', 'SUCCESS', 200,
            f"Company '{obj.name}' ({obj.code}) updated successfully",
            entity_id=obj.id, payload=raw_payload, level='PLATFORM'
        )
        return {
            'success': True,
            'message': 'Company updated successfully',
            'data': self.schema(exclude=tuple(self.obj_exclude), only=tuple(self.obj_only)).dump(obj).data
        }, 200
