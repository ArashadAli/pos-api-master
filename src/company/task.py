import calendar
import re
import secrets
from datetime import datetime
from sqlalchemy import extract, func, or_

from src import db
from src.user.models import Role, User
from src.utils.security import get_user_scope, has_permission
from .models import Company
from src.store.models import Store, UserStore
from src.rider.models import Rider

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


def prepare_company_admins(company, created_by=None):
    if not company.users:
        return

    company_admin_role = Role.query.filter_by(name='company_admin', company_id=None).first()
    if company_admin_role is None:
        company_admin_role = Role(
            name='company_admin',
            description='Company Admin',
            is_system=True,
            scope='COMPANY'
        )
        db.session.add(company_admin_role)

    now = datetime.utcnow()
    for admin_user in company.users:
        admin_user.active = True
        admin_user.confirmed_at = now
        admin_user.created_by = created_by
        admin_user.roles = [company_admin_role]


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


def get_company_dashboard_stats(user):

    company_id = user.company_id
    scope = get_user_scope(user)
    result = {
        'scope': scope,
        'stores': None,
        'riders': None,
        'users': None,
        'roles': None,
    }

    if has_permission('view_store', user):
        store_qs = Store.query.filter(Store.company_id == company_id)
        if scope == 'STORE':
            store_qs = store_qs.join(UserStore, Store.id == UserStore.store_id).filter(UserStore.user_id == user.id)

        total_stores = store_qs.count()
        active_stores = store_qs.filter(Store.is_active.is_(True)).count()
        recent_stores = store_qs.order_by(Store.created_on.desc()).limit(5).all()
        result['stores'] = {
            'total': total_stores,
            'active': active_stores,
            'inactive': total_stores - active_stores,
            'recent': [
                {
                    'id': s.id,
                    'name': s.name,
                    'code': s.code,
                    'city': s.city,
                    'is_active': s.is_active,
                    'created_on': s.created_on.isoformat() if s.created_on else None,
                }
                for s in recent_stores
            ],
        }

    if has_permission('view_rider', user):
        rider_qs = Rider.query.filter(Rider.company_id == company_id)
        if scope == 'STORE':
            rider_qs = rider_qs.filter(
                or_(
                    ~Rider.stores.any(),
                    Rider.stores.any(Store.users.any(User.id == user.id))
                )
            )

        total_riders = rider_qs.count()
        active_riders = rider_qs.filter(Rider.is_active.is_(True)).count()
        open_riders = rider_qs.filter(~Rider.stores.any()).count()
        recent_riders = rider_qs.order_by(Rider.created_on.desc()).limit(5).all()
        result['riders'] = {
            'total': total_riders,
            'active': active_riders,
            'inactive': total_riders - active_riders,
            'open': open_riders,
            'store_linked': total_riders - open_riders,
            'recent': [
                {
                    'id': r.id,
                    'name': r.name,
                    'mobile_number': r.mobile_number,
                    'vehicle_type': r.vehicle_type,
                    'is_active': r.is_active,
                    'is_open': len(r.stores or []) == 0,
                    'store_count': len(r.stores or []),
                    'created_on': r.created_on.isoformat() if r.created_on else None,
                }
                for r in recent_riders
            ],
        }

    if has_permission('view_user', user):
        user_qs = User.query.filter(User.company_id == company_id)
        total_users = user_qs.count()
        active_users = user_qs.filter(User.active.is_(True)).count()
        result['users'] = {
            'total': total_users,
            'active': active_users,
            'inactive': total_users - active_users,
        }

    if has_permission('view_role', user):
        total_roles = Role.query.filter(Role.company_id == company_id).count()
        result['roles'] = {
            'total': total_roles,
        }

    return result
