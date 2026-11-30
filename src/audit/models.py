from sqlalchemy.dialects.postgresql import UUID, JSONB
from src import db, BaseMixin, ReprMixin


class AuditLog(BaseMixin, db.Model, ReprMixin):
    __repr_fields__ = ['id', 'module', 'action', 'outcome']

    actor_id = db.Column(UUID(as_uuid=False), db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True, index=True)
    actor_name = db.Column(db.String(80), nullable=True)
    actor_email = db.Column(db.String(127), nullable=True)
    actor_role = db.Column(db.String(80), nullable=True)

    level = db.Column(db.String(20), nullable=False, index=True)  # PLATFORM or COMPANY
    company_id = db.Column(UUID(as_uuid=False), db.ForeignKey('company.id', ondelete='CASCADE'), nullable=True, index=True)
    store_id = db.Column(UUID(as_uuid=False), nullable=True, index=True)

    module = db.Column(db.String(40), nullable=False, index=True)
    action = db.Column(db.String(50), nullable=False, index=True)
    entity_id = db.Column(UUID(as_uuid=False), nullable=True, index=True)

    http_method = db.Column(db.String(10), nullable=True)
    endpoint = db.Column(db.String(255), nullable=True)

    outcome = db.Column(db.String(20), nullable=False, index=True)  # SUCCESS or FAILED
    failure_stage = db.Column(db.String(30), nullable=False, default='NONE')
    http_status = db.Column(db.Integer, nullable=False)
    message = db.Column(db.Text, nullable=False)
    payload = db.Column(JSONB, nullable=True)
