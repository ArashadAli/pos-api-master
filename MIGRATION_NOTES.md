# ODMS Migration Notes

This document covers the database migrations, manual SQL updates, dependency changes, and verification steps required when setting up a fresh database or upgrading an existing ODMS database.

---

## 1. Prerequisites & Dependencies

### Backend
Install the updated Python packages inside the virtual environment:

```powershell
.\venv\Scripts\pip.exe install -r requirements.txt
```

New packages added during ODMS development:
- `phonenumbers` (E.164 phone number validation and normalization)
- `flask-swagger-ui` (OpenAPI 3.0 Swagger UI at `/api/docs`)
- `requests` (backend proxy for Geoapify India address autocomplete)

### Frontend
Install frontend dependencies inside `frontend/`:

```powershell
cd frontend
npm install
```

New package added:
- `libphonenumber-js` (country code selector and ISO-based mobile length/validation)

### Environment Variables (`.env`)
Make sure the backend `.env` file includes:

```env
SQLALCHEMY_DATABASE_URI=postgresql://<user>:<password>@localhost:5432/<db_name>
SECRET_KEY=<your-secret-key>
SECURITY_PASSWORD_SALT=<your-password-salt>
GEOAPIFY_API_KEY=<your-geoapify-key>
```

Note: `GEOAPIFY_API_KEY` stays strictly on the backend and is never exposed in Angular environment files.

---

## 2. Fresh Database Setup

If you are setting up a brand new PostgreSQL database:

```powershell
$env:FLASK_APP="manager.py"
.\venv\Scripts\flask.exe create-db
.\venv\Scripts\flask.exe create-super-admin -e admin@odms.com -p "StrongPass@1" -n "Super Admin" -m "+919999999999"
```

`create-db` enables the `uuid-ossp` extension and creates all current tables directly from the SQLAlchemy models (`company`, `user`, `role`, `permission`, `user_role`, `role_permission`, `store`, `user_store`, `rider`, `rider_store`, `audit_log`).

After creating the tables, seed the `permission` catalogue (`PLATFORM` and `COMPANY` permissions) and attach all `COMPANY` permissions to the shared `company_admin` system role (`company_id = NULL`, `is_system = true`, `scope = 'COMPANY'`).

---

## 3. Upgrading an Existing Database

### Step 1: Take a backup first

```powershell
pg_dump -U postgres -d <db_name> -F c -f backup_before_odms_upgrade.dump
```

### Step 2: Run Alembic migrations

```powershell
$env:FLASK_APP="manager.py"
.\venv\Scripts\flask.exe db upgrade
```

Included revisions in `migrations/versions/`:
- `c141f3fba267` — initial ODMS auth tables
- `3f4763d1a7cd` — `company` table and `user.company_id`
- `6d271ae95c6d` — `company` and `audit_log` tables
- `e5b7888d7e87` — change `company` status to `is_active` boolean
- `e40924331995` — RBAC columns on `role`/`permission` and `role_permission` table
- `52a54446baf6` — enforce single role per user (`UNIQUE` on `user_role.user_id`)
- `704fe39970d0` — `user.manager_id`
- `3134e1c40534` — unique constraint on `store.code`

### Step 3: Post-Alembic manual SQL changes

Some late schema updates were applied directly in pgAdmin after the Alembic revisions above. Run these if upgrading an older database:

#### a) Company `city` and `pincode` (mandatory)
```sql
ALTER TABLE company ADD COLUMN IF NOT EXISTS city VARCHAR(100);
ALTER TABLE company ADD COLUMN IF NOT EXISTS pincode VARCHAR(6);

-- Backfill existing rows before setting NOT NULL
UPDATE company
SET city = COALESCE(city, 'Unknown'),
    pincode = COALESCE(pincode, '000000')
WHERE city IS NULL OR pincode IS NULL;

ALTER TABLE company ALTER COLUMN city SET NOT NULL;
ALTER TABLE company ALTER COLUMN pincode SET NOT NULL;
```

#### b) Store address fields and optional category
```sql
ALTER TABLE store ALTER COLUMN category DROP NOT NULL;
ALTER TABLE store ADD COLUMN IF NOT EXISTS city VARCHAR(60);
ALTER TABLE store ADD COLUMN IF NOT EXISTS pincode VARCHAR(10);
ALTER TABLE store ADD COLUMN IF NOT EXISTS full_address TEXT;
```

#### c) Rider table cleanup
`category` and `user_id` were dropped from `rider` (Open vs Store-linked is derived directly from `rider_store`), and `vehicle_type` / `vehicle_number` were made mandatory:

```sql
ALTER TABLE rider DROP COLUMN IF EXISTS user_id;
ALTER TABLE rider DROP COLUMN IF EXISTS category;

-- Backfill any existing NULL vehicle fields before setting NOT NULL
UPDATE rider SET vehicle_type = 'bike' WHERE vehicle_type IS NULL;
UPDATE rider SET vehicle_number = 'NA' WHERE vehicle_number IS NULL;

ALTER TABLE rider ALTER COLUMN vehicle_type SET NOT NULL;
ALTER TABLE rider ALTER COLUMN vehicle_number SET NOT NULL;
```

#### d) E.164 phone number backfill (existing 10-digit Indian numbers)
```sql
UPDATE "user" SET mobile_number = '+91' || mobile_number WHERE mobile_number NOT LIKE '+%';
UPDATE store SET contact_number = '+91' || contact_number WHERE contact_number NOT LIKE '+%';
UPDATE rider SET mobile_number = '+91' || mobile_number WHERE mobile_number NOT LIKE '+%';
```

#### e) UTC timestamp adjustment (optional, for old IST audit log rows)
`BaseMixin.created_on` and `updated_on` now store UTC timestamps. If old `audit_log` rows were saved in local IST (+05:30), shift them once so they display accurately in the UI:

```sql
UPDATE audit_log
SET created_on = created_on - INTERVAL '5 hours 30 minutes',
    updated_on = updated_on - INTERVAL '5 hours 30 minutes';
```

---

## 4. Behavioral & API Changes to Note

- **Phone numbers:** `user.mobile_number`, `store.contact_number`, and `rider.mobile_number` now require E.164 format with country code (e.g. `+919876543210`).
- **Passwords:** New company admins and company users must meet the strong password rule (min 6 characters, at least 1 uppercase, 1 lowercase, 1 number, 1 special character; no 20-char max cap). Existing logins are unaffected.
- **Company API:** `POST /api/v1/companies` now requires `city` and 6-digit `pincode`. `GET /api/v1/companies` and `GET /api/v1/companies/<id>` return an `admins` array (`company_admin` users only) while keeping `users` as `load_only`.
- **Rider visibility (`STORE` scope):** Store-scoped users only see riders linked to their assigned stores (company-wide open riders are visible only to `COMPANY`-scoped users).
- **Timestamps:** All `created_on` and `updated_on` values are stored in UTC and converted to local time on the frontend.
- **Swagger UI:** Available at `http://localhost:5000/api/docs` with raw OpenAPI 3.0.3 JSON at `http://localhost:5000/api/v1/openapi.json`.

---

## 5. Post-Migration Verification

1. Start the Flask backend and open `http://localhost:5000/api/docs` to confirm Swagger UI loads.
2. Log in as Super Admin (`POST /api/v1/login/`) and check `GET /api/v1/me`.
3. Onboard a test company with address autocomplete (`city` and `pincode` filled) and verify the `company_admin` appears in the company View modal.
4. Log in as the Company Admin, create a `STORE`-scoped custom role, create a user, create a store, assign the user, and create a store-linked rider.
5. Log in as the `STORE`-scoped user and verify they only see their assigned store, its linked riders, and scoped dashboard stats.

---

## 6. Rollback

If an upgrade fails on an existing database:

```powershell
# Roll back the last Alembic revision
$env:FLASK_APP="manager.py"
.\venv\Scripts\flask.exe db downgrade

# Or restore the pre-migration backup
pg_restore -U postgres -d <db_name> --clean --if-exists backup_before_odms_upgrade.dump
```
