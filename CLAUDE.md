# Phoenix Counselling website

Angular 20 marketing site for a counselling practice in Chennai, prerendered to static HTML.
There is no backend or database.

Read [docs/README.md](docs/README.md) first; it says which document covers what.

## Admin app

`admin-api/` is a private client records API (FastAPI). Read
[docs/admin/README.md](docs/admin/README.md) and [docs/admin/plan.md](docs/admin/plan.md) before
changing it. Never use real client data, and never log or commit secrets or clinical text.
Its screens are in `src/app/features/admin/`, at `/admin`, left out of the production build
([docs/admin/ui.md](docs/admin/ui.md)). Never let analytics or third-party scripts onto them.
Checks, from `admin-api/`: `uv run ruff check .` · `uv run mypy app` · `uv run pytest`

## Commands (Node 22, see `.nvmrc`)

`npm start` · `npm run build` · `npm run test:ci` · `npm run lint` · `npm run format`

## Rules

- Do not push without being asked: a push to `main` deploys to the live site.
- Do not change service slugs: they are public URLs.
- Page text belongs in the data files, business details in `src/app/core/config/site.config.ts`.
- Keep the Google Tag Manager snippets in `src/index.html` (they skip `/admin`).
- Before finishing a change, run `format:check`, `lint`, `test:ci` and `build`.
- Update the matching file in `docs/` when behaviour or structure changes.
