# Contributing to SupplyGuard

Thank you for contributing to SupplyGuard!

## Development Setup

1. **Backend**:
   ```bash
   cd backend
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements-dev.txt
   cp .env.example .env
   uvicorn app.main:app --reload
   ```
2. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Workflow & Checks

Before opening a pull request, make sure every check passes locally:

```bash
# Backend lint & tests
cd backend && venv/bin/ruff check app scripts tests && venv/bin/pytest -v

# Frontend lint, unit tests, production build & bundle budget
cd frontend && npm run lint && npm test && npm run build && npm run check:bundle

# End-to-end Playwright suite (with backend & frontend running)
cd frontend && npm run test:e2e
```

## Guidelines

- Keep rule-based fallbacks deterministic and tested in `backend/tests/`.
- Never commit `.env` files, API keys, webhook URLs, or SQLite `.sqlite3*` database files.
- Add or update tests and documentation for any new API endpoint, migration, or UI flow.
