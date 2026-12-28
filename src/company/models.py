from sqlalchemy.dialects.postgresql import UUID
from src import db, BaseMixin, ReprMixin


class Company(BaseMixin, db.Model, ReprMixin):
    name = db.Column(db.String(120), unique=True, nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    address = db.Column(db.Text, nullable=False)
    city = db.Column(db.String(100), nullable=False)
    pincode = db.Column(db.String(6), nullable=False)
    is_active = db.Column(db.Boolean(), nullable=False, default=True)

    created_by = db.Column(
        UUID(as_uuid=False),
        db.ForeignKey('user.id', use_alter=True, name='fk_company_created_by', ondelete='SET NULL'),
        nullable=True
    )

    creator = db.relationship('User', foreign_keys=[created_by])

    @property
    def admins(self):
        from src.user.models import User, Role
        return (User.query.join(User.roles).filter(User.company_id == self.id, Role.name == 'company_admin').all())
