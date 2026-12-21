# PharmaFlow — Final Architecture

PharmaFlow is the multi-tenant pharma wholesale management product under Hind Tech Group (HTG).

## HTG business hierarchy

**Hind Tech Group (HTG)** is the parent technology/business group.

- HTG Super Admin: group-level control across HTG business units and tenant shops.
- Business Admin: controls one specific HTG business/tenant.
- Manager: all Employee work + Manager work within that business.
- Employee: employee work only within that business.

For the Hind Pharma customer tenant:

`HTG Super Admin → Hind Pharma Admin → Manager → Employee`

`super_admin` remains the internal technical role identifier, but the user-facing role name is **HTG Super Admin**. The `admin` role is the business-level Admin and is tenant-scoped.

## Application clients and deployment boundary

- **Web application:** deployed to cPanel and served by the FastAPI/Passenger application.
- **Backend:** deployed to cPanel as the server application.
- **Android:** source code stays in the GitHub repository; build and distribute separately as an Android application when required.
- **iOS:** source code stays in the GitHub repository; build and distribute separately through the Apple toolchain when required.

Android and iOS source folders are not copied to the cPanel production server. Their presence in GitHub does not mean they are part of the server deployment.

## Common order flow

Admin, Manager and Employee use exactly the same order flow:

`Home → Medical List → Select Medical → Product List → Select Products → Final Order → Submit Order`

There is no automatic jump to Final Order. Browser Back should follow the same natural sequence.

## Daily Calling

Admin, Manager and Employee can use:

`Home → Daily Calling → Today's Medicals → Medical Name + Mobile → Tap Mobile → Call → isCall automatically recorded → Picked / Not Picked`

There is no Create Order button after a call. If an order is needed, the user returns to Home and follows the normal order flow.

`isCall` is system-generated, not user-selectable. The server enforces a 10-second cooldown between call events. Rapid calling/suspicious activity is for Admin reporting only and is not shown to Employees.

## Shop Home

Admin, Manager and Employee all land on their shop's public Home after login. The Home is the central launcher.

- Employee: Daily Calling + Medical List.
- Manager: Employee functions + Manager Dashboard.
- Admin: Employee/Manager functions + Admin Dashboard.

The same shop Home can be opened publicly without login. Login is required for protected operations.

## Multi-tenant shops

One PharmaFlow application serves multiple shops. The URL hierarchy is:

`Hind Tech Group → PharmaFlow → Customer/Tenant`

Tenant URL:

`/pharmaflow/{customer-slug}`

Examples: `/pharmaflow/xyz-pharma`, `/pharmaflow/abc-pharma`, and `/pharmaflow/hind-pharma`.

The same PharmaFlow Home template is rendered for every tenant. The URL slug identifies the public tenant page, but is not a permission mechanism. Protected API access must derive the business identity from the authenticated token/admin relationship.

## Database architecture

One database per environment, not separate databases per shop:

- Local development/testing: SQLite.
- Production/live hosting: MySQL on the hosting server, selected through `DATABASE_URL`.
- Shops are tenants inside the same production database.

## Deployment architecture

Production URL: `https://pharmaflow.hindtechgroup.co.in`

`Browser → cPanel Passenger → FastAPI/Python → MySQL`

Local development:

`Browser → FastAPI/Python → SQLite`

GitHub Pages is a static prototype only, not the production FastAPI host. Android/iOS builds are separate client releases and are not part of cPanel deployment.

## Production configuration

Set `DATABASE_URL` in the hosting environment to the MySQL connection string. Never commit the real MySQL username/password to GitHub.
