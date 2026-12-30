from sqlalchemy.dialects.postgresql import UUID
from src import db, BaseMixin, ReprMixin


class Rider(BaseMixin, db.Model, ReprMixin):
    __table_args__ = (
        db.UniqueConstraint('company_id', 'mobile_number', name='uq_rider_company_mobile'),
        db.UniqueConstraint('company_id', 'email', name='uq_rider_company_email')
    )

    company_id = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('company.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    name = db.Column(db.String(80), nullable=False)
    mobile_number = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(127), nullable=True)
    vehicle_type = db.Column(db.String(30), nullable=False)
    vehicle_number = db.Column(db.String(30), nullable=False)
    is_active = db.Column(db.Boolean(), nullable=False, default=True)
    
    created_by = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('user.id', use_alter=True, name='fk_rider_created_by', ondelete='SET NULL'),
        nullable=True
    )

    company = db.relationship('Company', backref='riders')
    creator = db.relationship('User', foreign_keys=[created_by])
    stores = db.relationship(
        'Store',
        secondary='rider_store',
        backref=db.backref('riders', lazy='select')
    )


class RiderStore(BaseMixin, db.Model):
    __table_args__ = (
        db.UniqueConstraint('rider_id', 'store_id', name='uq_rider_store'),
    )

    rider_id = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('rider.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    store_id = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('store.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    rider = db.relationship('Rider', foreign_keys=[rider_id])
    store = db.relationship('Store', foreign_keys=[store_id])
