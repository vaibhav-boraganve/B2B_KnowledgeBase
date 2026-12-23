# TeamBoard: B2B Knowledge Base API

Backend for an AI-powered knowledge base sold as an API. Companies register, get an API key and a JWT, and search curated technical Q&A. Every query is logged, and platform admins can see usage across all companies.

**Stack:** Python 3.11, Django 5.2, Django REST Framework, SimpleJWT, PostgreSQL 16 (Docker)

## Setup

You need Python 3.10+ and Docker.

### 1. Install dependencies

```bash
git clone https://github.com/vaibhav-boraganve/B2B_KnowledgeBase.git
cd B2B_KnowledgeBase
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Set up the database

```bash
cp .env.example .env     # then replace the placeholder values
docker compose up -d --wait
```

Docker Compose and Django both read credentials from `.env`. The database is published on port **5433** so it doesn't clash with a local Postgres on 5432.

To inspect it in pgAdmin, register a server with host `localhost`, port `5433`, and the database, user and password from your `.env`.

### 3. Apply migrations

```bash
python manage.py migrate
```

### 4. Seed the knowledge base

```bash
python manage.py seed_kb
```

This adds 13 entries across all five categories. It is safe to run again.

### 5. Run the server

```bash
python manage.py runserver
```

The API is now at `http://127.0.0.1:8000`.

### 6. Create a platform admin

Registration always creates a `client`. To promote a registered account:

```bash
python manage.py set_role <username> admin
```

You can also change `role` to `admin` in the `api_company` table using pgAdmin.

## Endpoints

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Public | Create a company; returns its API key and a JWT |
| POST | `/api/auth/login/` | Public | Returns a fresh JWT, the company name and the API key |
| POST | `/api/kb/query/` | JWT | Search the knowledge base; logs the query |
| GET | `/api/admin/usage-summary/` | JWT, admin role | Total queries, active companies, top 5 search terms |

Send the token as `Authorization: Bearer <access>`. Tokens last 60 minutes.

```bash
curl -X POST http://127.0.0.1:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username": "acmecorp", "password": "securepass123", "company_name": "Acme Corp", "email": "dev@acmecorp.com"}'

curl -X POST http://127.0.0.1:8000/api/kb/query/ \
  -H "Authorization: Bearer <access>" \
  -H "Content-Type: application/json" \
  -d '{"search": "select_related"}'
```

## Tests

```bash
python manage.py test
```

### Postman

Import `postman/TeamBoard.postman_collection.json`, then with the server running and the knowledge base seeded:

1. Run the **Setup** folder. It registers `teamboard_admin` and saves its token.
2. Run `python manage.py set_role teamboard_admin admin`.
3. Run the **Scenarios** folder in order.

| # | Scenario | Expected |
|---|---|---|
| 01 | Register company | 201 |
| 02 | Register duplicate username | 400 |
| 03 | Login with valid credentials | 200 |
| 04 | Login with wrong password | 401 |
| 05 | KB query with matches | 200 |
| 06 | KB query with no matches | 200, count 0 |
| 07 | KB query with `search` missing | 400 |
| 08 | KB query with blank `search` | 400 |
| 09 | KB query without a token | 401 |
| 10 | Usage summary as client | 403 |
| 11 | Usage summary as admin | 200 |

The admin token expires after 60 minutes; run Setup again to refresh it.

## Design notes

- **Secure by default.** JWT authentication is global; only register and login opt out.
- **Identity comes from the token.** The company is always `request.user.company`, never a value in the request body.
- **API keys are created in a signal.** `api/signals.py` runs on `post_save` of `User`. It checks `created` rather than `instance._state.adding`, because Django sets `_state.adding` to `False` before `post_save` fires.
- **Queries and logs are atomic.** The search and its `QueryLog` row share one `transaction.atomic()` block, and queries with zero results are logged too.
- **Admin access uses the company role.** `IsAdminUser` checks `Company.role`, not `is_staff` or `is_superuser`.
