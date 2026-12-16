from sqlalchemy.dialects.postgresql import UUID
from src import db, BaseMixin, ReprMixin


class Store(BaseMixin, db.Model, ReprMixin):
    __table_args__ = (
        db.UniqueConstraint('company_id', 'name', name='uq_store_company_name'),
    )

    company_id = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('company.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    name = db.Column(db.String(60), nullable=False)
    category = db.Column(db.String(60), nullable=True)
    contact_number = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(127), nullable=True)
    city = db.Column(db.String(60), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    full_address = db.Column(db.Text, nullable=False)
    code = db.Column(db.String(50), nullable=False, index=True, unique=True)
    is_active = db.Column(db.Boolean(), nullable=False, default=True)

    created_by = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('user.id', use_alter=True, name='fk_store_created_by', ondelete='SET NULL'),
        nullable=True
    )

    company = db.relationship('Company', backref='stores')
    creator = db.relationship('User', foreign_keys=[created_by])
    users = db.relationship(
        'User',
        secondary='user_store',
        backref=db.backref('stores', lazy='select')
    )


class UserStore(BaseMixin, db.Model):
    __table_args__ = (
        db.UniqueConstraint('user_id', 'store_id', name='uq_user_store'),
    )

    user_id = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    store_id = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('store.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    user = db.relationship('User', foreign_keys=[user_id])
    store = db.relationship('Store', foreign_keys=[store_id])
