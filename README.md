# PharmaFlow — by Hind Tech Group

PharmaFlow is the multi-tenant pharma wholesale management platform under Hind Tech Group.

## Deployment target

Production hosting:

- cPanel / CloudLinux Passenger
- FastAPI + Python
- MySQL
- Live host: `pharmaflow.hindtechgroup.co.in`

The repository also supports local development with SQLite.

## Production architecture

```
Browser
  ↓
pharmaflow.hindtechgroup.co.in
  ↓
cPanel Passenger
  ↓
web/Backend/passenger_wsgi.py
  ↓
FastAPI app in web/Backend/main.py
  ↓
MySQL selected by DATABASE_URL
```

## Canonical backend files

```
web/
├── Backend/
│   ├── main.py
│   ├── database.py
│   ├── passenger_wsgi.py
│   └── requirements.txt
├── Helper/                 # Shared Python authentication/password helpers
├── View/
├── View Model/
├── Assets/
└── ...
```

## cPanel Python Application

Use these values when creating the fresh application:

- Application root: `<your-cPanel-repository-directory>/web/Backend`
- Startup file: `passenger_wsgi.py`
- Application entry point: `application`
- Python version: use the Python version supported by the hosting account
- Dependencies: install `web/Backend/requirements.txt`

The Passenger app should be created against the **Backend directory**, not the repository root and not the static `web` directory.

## Environment variables

Local:

```
DATABASE_URL=sqlite:///./hind_pharma.db
PHARMAFLOW_ENV=development
PHARMAFLOW_SEED_DEMO_DATA=true
PHARMAFLOW_AUTH_SECRET=<local-secret>
```

Production:

```
DATABASE_URL=mysql+pymysql://<user>:<password>@<mysql-host>:3306/<database>
PHARMAFLOW_ENV=production
PHARMAFLOW_SEED_DEMO_DATA=false
PHARMAFLOW_AUTH_SECRET=<long-random-secret>
PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_USERNAME=<first-super-admin-username>
PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_PASSWORD=<unique-password-at-least-16-characters>
PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_NAME=<display-name>
```

On the first production startup, these bootstrap values create the first HTG Super Admin only when the table is empty. Remove the bootstrap password from cPanel after the first successful startup. Never commit production database credentials, bootstrap passwords, or auth secrets.

## Health check

Once Passenger is running:

`GET /api/health`

Expected response includes:

```json
{
  "status": "ok",
  "product": "PharmaFlow",
  "brand": "Hind Tech Group"
}
```

The exact `database` field identifies whether the running process selected SQLite or MySQL.

## Tenant routes

Public tenant route pattern:

`/pharmaflow/{customer-slug}`

Example:

`/pharmaflow/hind-pharma`

Protected application APIs use the authenticated tenant/business relationship; the URL slug is not a permission mechanism.

## Fresh deployment rule

For the new deployment, do not copy the previous cPanel Python environment, `.htaccess`, generated `.pyc`, local SQLite database, or old Passenger process settings.

Deploy the repository into a clean directory, create a new Python application/virtual environment, configure MySQL, install dependencies, then restart Passenger.

GitHub Pages remains a static prototype only; it is not the production FastAPI host.
