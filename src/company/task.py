import calendar
import re
import secrets
from datetime import datetime
from flask_security.utils import encrypt_password
from sqlalchemy import extract, func

from src import db
from src.user.models import User, Role
from .models import Company

CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def generate_company_code(company_name):
    words = re.findall(r'[A-Za-z0-9]+', company_name or '')
    first_word = (words[0].upper() if words else 'COMP')[:25]
    date_part = datetime.utcnow().strftime('%Y-%m')

    while True:
        suffix = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(4))
        candidate = f"{date_part}-{suffix}-{first_word}"
        if not Company.query.filter_by(code=candidate).first():
            return candidate


def create_company_admin(company, admin_data, created_by=None):
    company_admin_role = Role.query.filter_by(name='company_admin', company_id=None).first()
    if company_admin_role is None:
        company_admin_role = Role(
            name='company_admin',
            description='Company Admin',
            is_system=True,
            scope='COMPANY'
        )
        db.session.add(company_admin_role)

    admin_user = User(
        email=admin_data['admin_email'].strip().lower(),
        name=admin_data['admin_name'].strip(),
        mobile_number=admin_data['admin_mobile'].strip(),
        password=encrypt_password(admin_data['admin_password']),
        active=True,
        confirmed_at=datetime.utcnow(),
        created_by=created_by,
    )
    admin_user.roles.append(company_admin_role)
    company.users.append(admin_user)
    return admin_user


def get_company_stats(year_param=None):
    now = datetime.utcnow()
    current_year = now.year
    current_month = now.month

    selected_year = current_year
    if year_param is not None:
        try:
            parsed_year = int(year_param)
            if 2000 <= parsed_year <= current_year:
                selected_year = parsed_year
        except (TypeError, ValueError):
            selected_year = current_year

    total = Company.query.count()
    active = Company.query.filter_by(is_active=True).count()
    inactive = Company.query.filter_by(is_active=False).count()

    current_month_count = Company.query.filter(
        extract('year', Company.created_on) == current_year,
        extract('month', Company.created_on) == current_month
    ).count()

    earliest = db.session.query(func.min(Company.created_on)).scalar()
    min_year = min(earliest.year, current_year) if earliest else current_year
    available_years = list(range(current_year, min_year - 1, -1))

    rows = (
        db.session.query(
            extract('month', Company.created_on).label('month'),
            func.count(Company.id).label('count')
        )
        .filter(extract('year', Company.created_on) == selected_year)
        .group_by(extract('month', Company.created_on))
        .all()
    )
    month_counts = {int(r.month): int(r.count) for r in rows if r.month is not None}

    monthly_trend = [
        {
            'month': m,
            'label': calendar.month_abbr[m],
            'count': month_counts.get(m, 0)
        }
        for m in range(1, 13)
    ]

    return {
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
