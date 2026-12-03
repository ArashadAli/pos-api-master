from sqlalchemy.dialects.postgresql import UUID
from flask_security import RoleMixin, UserMixin
from sqlalchemy import UniqueConstraint

from src import db, BaseMixin, ReprMixin


class UserRole(BaseMixin, db.Model):
    user_id = db.Column(UUID(as_uuid=False), db.ForeignKey('user.id', ondelete='CASCADE'), index=True, nullable=False)
    role_id = db.Column(UUID(as_uuid=False), db.ForeignKey('role.id', ondelete='CASCADE'), index=True, nullable=False)

    user = db.relationship('User', foreign_keys=[user_id])
    role = db.relationship('Role', foreign_keys=[role_id])

    __table_args__ = (UniqueConstraint('user_id', 'role_id', name='uq_user_role'),)


class Role(BaseMixin, db.Model, RoleMixin, ReprMixin):
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255))

    users = db.relationship('User', back_populates='roles', secondary='user_role')


class User(BaseMixin, db.Model, UserMixin, ReprMixin):
    email = db.Column(db.String(127), unique=True, nullable=False)
    password = db.Column(db.String(255), default='', nullable=False)
    name = db.Column(db.String(55), nullable=False)
    mobile_number = db.Column(db.String(20), unique=True, nullable=False)

    active = db.Column(db.Boolean(), default=True)
    confirmed_at = db.Column(db.DateTime())
    last_login_at = db.Column(db.DateTime())
    current_login_at = db.Column(db.DateTime())

    last_login_ip = db.Column(db.String(45))
    current_login_ip = db.Column(db.String(45))
    login_count = db.Column(db.Integer)

    company_id = db.Column(UUID(as_uuid=False), db.ForeignKey('company.id', ondelete='RESTRICT'), nullable=True, index=True)
    created_by = db.Column(UUID(as_uuid=False), db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)

    company = db.relationship('Company', foreign_keys=[company_id], backref=db.backref('users', lazy='dynamic'))
    roles = db.relationship('Role', back_populates='users', secondary='user_role')


class Permission(BaseMixin, db.Model, ReprMixin):
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255))

