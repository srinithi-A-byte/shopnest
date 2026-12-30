# SHOPNEST – E-commerce Web Application

A full-stack catalogue and shopping cart application with product CRUD, JWT sign-in, stock-aware checkout and order history.

## Included
- React + Vite frontend and Flask REST API backend
- SQLite database by default; optional MySQL via `DATABASE_URL`
- JWT login, protected API routes, CRUD workflows, validation and search
- Demo account: **admin@example.com** / **Admin123!**

## Run locally (Windows PowerShell)
1. Install Python 3.10+ and Node.js 18+.
2. Backend: `cd backend` → `py -m venv .venv` → `.venv\Scripts\Activate.ps1` → `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` (the defaults run with SQLite) and start: `python app.py`.
4. Open a second terminal: `cd frontend` → `npm install` → copy `.env.example` to `.env` → `npm run dev`.
5. Open the Vite URL shown (normally http://localhost:5173) and sign in with the demo account above.

## MySQL (optional)
Create a database, then set `DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost:3306/DB_NAME` in `backend/.env`. Restart the API. SQLAlchemy creates the tables automatically.

## API
- `GET /api/health`
- `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me`
- See the project-specific endpoints in `backend/app.py`.

**Security note:** demo credentials and development secrets are for local practice only. Change all secrets and create a private admin account before deployment. This starter is an educational portfolio project, not a production-hardened commercial system.
