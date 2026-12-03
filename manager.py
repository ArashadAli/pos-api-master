import os
from datetime import datetime
import click
from flask_migrate import Migrate
from dotenv import load_dotenv

load_dotenv()

from src import api, db, ma, create_app, configs, bp, security

config_name = os.environ.get('PYTH_SRVR', 'default')
config = configs.get(config_name, configs['default'])

extensions = [api, db, ma, security]
bps = [bp]

# Create Flask application instance
app = create_app(__name__, config, extensions=extensions, blueprints=bps)

# Migrate automatically registers 'flask db' command
migrate = Migrate(app, db)


@app.shell_context_processor
def make_shell_context():
    return dict(app=app, db=db, ma=ma, config=config)


@app.cli.command("create-db")
def create_db():
    db.session.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    db.session.commit()
    db.create_all()
    print("Database tables created successfully.")


@app.cli.command("create-super-admin")
@click.option("-e", "--email", required=True, help="Super Admin email address")
@click.option("-p", "--password", required=True, help="Super Admin password")
@click.option("-n", "--name", default="Super Admin", help="Super Admin name")
@click.option("-m", "--mobile", default="9999999999", help="Mobile number")
def create_super_admin(email, password, name, mobile):
    """Create (or update) a confirmed 'super_admin' user for ODMS."""
    from flask_security.utils import encrypt_password
    from src.utils.security import user_data_store
    from src.user.models import User, Role

    role = Role.query.filter_by(name='super_admin', company_id=None).first()
    if role is None:
        role = Role(name='super_admin', description='Platform Super Admin', is_system=True, scope='GLOBAL')
        db.session.add(role)
        db.session.flush()

    user = User.query.filter_by(email=email).first()
    if user is None:
        user = user_data_store.create_user(email=email, name=name, mobile_number=mobile)

    user.password = encrypt_password(password)
    user.active = True
    user.confirmed_at = user.confirmed_at or datetime.utcnow()

    if role not in user.roles:
        user.roles.append(role)

    db.session.commit()
    print(f"Super Admin '{email}' ready.")


@app.cli.command("seed-rbac")
def seed_rbac_command():
    """Seed ODMS permissions catalogue and attach permissions to system roles."""
    from src.user.task import seed_rbac
    summary = seed_rbac()
    print(
        f"Seeded {summary['permissions']} permissions "
        f"(super_admin={summary['super_admin_permissions']}, "
        f"company_admin={summary['company_admin_permissions']})."
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
