from src import db
from .models import Permission, Role

PERMISSIONS_CATALOGUE = [
    # Platform-only permissions (Super Admin)
    ('view_company', 'company', 'view', 'PLATFORM', 'View onboarded companies'),
    ('add_company', 'company', 'add', 'PLATFORM', 'Onboard a new company'),
    ('change_company', 'company', 'change', 'PLATFORM', 'Edit company details'),
    ('change_company_status', 'company', 'change_status', 'PLATFORM', 'Activate or deactivate company'),

    # Company-level permissions (Company Admin & assignable to custom roles)
    ('view_dashboard', 'dashboard', 'view', 'COMPANY', 'View dashboard'),
    ('view_log', 'log', 'view', 'COMPANY', 'View audit logs'),

    ('view_role', 'role', 'view', 'COMPANY', 'View roles'),
    ('add_role', 'role', 'add', 'COMPANY', 'Create custom roles'),
    ('change_role', 'role', 'change', 'COMPANY', 'Update custom roles'),

    ('view_user', 'user', 'view', 'COMPANY', 'View company users'),
    ('add_user', 'user', 'add', 'COMPANY', 'Create company users'),
    ('change_user', 'user', 'change', 'COMPANY', 'Edit company users'),
    ('change_user_status', 'user', 'change_status', 'COMPANY', 'Activate or deactivate users'),
    ('assign_user_manager', 'user', 'assign', 'COMPANY', 'Assign manager to user'),

    ('view_store', 'store', 'view', 'COMPANY', 'View stores'),
    ('add_store', 'store', 'add', 'COMPANY', 'Create stores'),
    ('change_store', 'store', 'change', 'COMPANY', 'Edit stores'),
    ('change_store_status', 'store', 'change_status', 'COMPANY', 'Activate or deactivate stores'),
    ('assign_store_user', 'store', 'assign', 'COMPANY', 'Assign users to stores'),

    ('view_rider', 'rider', 'view', 'COMPANY', 'View riders'),
    ('add_rider', 'rider', 'add', 'COMPANY', 'Create riders'),
    ('change_rider', 'rider', 'change', 'COMPANY', 'Edit riders'),
    ('change_rider_status', 'rider', 'change_status', 'COMPANY', 'Activate or deactivate riders'),
    ('map_rider_store', 'rider', 'map', 'COMPANY', 'Link riders to stores'),
]

SHARED_SUPER_ADMIN_PERMISSIONS = {'view_dashboard', 'view_log'}


def seed_rbac():
    perm_by_name = {}
    for name, module, action, level, description in PERMISSIONS_CATALOGUE:
        perm = Permission.query.filter_by(name=name).first()
        if perm is None:
            perm = Permission(name=name)
            db.session.add(perm)
        perm.module = module
        perm.action = action
        perm.level = level
        perm.description = description
        perm_by_name[name] = perm

    db.session.flush()

    super_admin = Role.query.filter_by(name='super_admin', company_id=None).first()
    if super_admin is None:
        super_admin = Role(name='super_admin', company_id=None)
        db.session.add(super_admin)
    super_admin.description = 'Platform Super Admin'
    super_admin.is_system = True
    super_admin.scope = 'GLOBAL'
    super_admin.permissions = [
        p for p in perm_by_name.values()
        if p.level == 'PLATFORM' or p.name in SHARED_SUPER_ADMIN_PERMISSIONS
    ]

    company_admin = Role.query.filter_by(name='company_admin', company_id=None).first()
    if company_admin is None:
        company_admin = Role(name='company_admin', company_id=None)
        db.session.add(company_admin)
    company_admin.description = 'Company Admin'
    company_admin.is_system = True
    company_admin.scope = 'COMPANY'
    company_admin.permissions = [
        p for p in perm_by_name.values()
        if p.level == 'COMPANY'
    ]

    db.session.commit()
    return {
        'permissions': len(perm_by_name),
        'super_admin_permissions': len(super_admin.permissions),
        'company_admin_permissions': len(company_admin.permissions),
    }
