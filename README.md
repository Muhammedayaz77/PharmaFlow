# PharmaFlow — by Hind Tech Group

PharmaFlow is the multi-tenant pharma wholesale management platform under Hind Tech Group (HTG).

## Production deployment

Production host: `https://pharmaflow.hindtechgroup.co.in`

- Hosting: cPanel / CloudLinux Passenger
- Backend: FastAPI + Python
- Production database: MySQL
- Local development database: SQLite
- cPanel application root: `web/Backend`
- Passenger startup file: `passenger_wsgi.py`
- Passenger entry point: `application`
- Dependencies: `web/Backend/requirements.txt`

The production request path is:

```
Browser
  → pharmaflow.hindtechgroup.co.in
  → cPanel Passenger
  → web/Backend/passenger_wsgi.py
  → FastAPI in web/Backend/main.py
  → MySQL via DATABASE_URL
```

## What gets uploaded to the production server?

Only the web application and Python backend needed to run PharmaFlow on cPanel. The Android and iOS folders are source-code projects for future mobile builds. They are kept in GitHub for development and version control; they are **not** uploaded to cPanel and are not part of the server deployment.

GitHub Pages is not the production FastAPI host.

## Backend files

```
web/Backend/
├── main.py
├── database.py
├── models.py
├── tenant_routes.py
├── passenger_wsgi.py
└── requirements.txt
```

The web frontend is under `web/`. cPanel serves the application through the FastAPI/Passenger setup; do not configure the Android or iOS folders as the application root.

## cPanel Python application

- Application URL: `pharmaflow.hindtechgroup.co.in`
- Application root: `<repository-directory>/web/Backend`
- Startup file: `passenger_wsgi.py`
- Application entry point: `application`
- Python version: choose a version supported by the hosting account and compatible with the dependencies.
- Install dependencies from `web/Backend/requirements.txt`.

## Environment variables

Local development:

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

The bootstrap values create the first HTG Super Admin only when the relevant table is empty. Remove the bootstrap password from cPanel after the first successful startup. Never commit production credentials, passwords, auth secrets, or real customer data to GitHub.

## Health check

After Passenger starts, test:

`GET /api/health`

Expected response includes status `ok`, product `PharmaFlow`, and brand `Hind Tech Group`. Confirm that the database reports MySQL in production.

## Tenant routes

Public tenant route pattern:

`/pharmaflow/{customer-slug}`

The URL slug identifies a public tenant page; it is not an authorisation mechanism. Protected API access must derive tenant identity from the authenticated relationship.

## Clean deployment rule

Deploy from the approved `main` branch into a clean cPanel directory. Create a fresh Python application/virtual environment, configure MySQL, install backend dependencies, initialise the schema, and restart Passenger. Do not copy old virtualenv folders, generated Python cache files, local SQLite databases, or old Passenger settings.
