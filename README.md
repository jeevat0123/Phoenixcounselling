# Phoenix Psychological Services

Website for <http://phoenixcounselling.in>: an Angular 20 app, prerendered to static HTML.

Full documentation: [docs/](docs/README.md).

## Setup

Requires Node 22 (see `.nvmrc`).

```bash
npm ci
npm start          # http://localhost:4200
```

| Command           | What it does                                         |
| ----------------- | ---------------------------------------------------- |
| `npm run build`   | Production build and `sitemap.xml` in `dist/phoenix` |
| `npm run test:ci` | Tests in headless Chrome                             |
| `npm run lint`    | ESLint                                               |
| `npm run format`  | Prettier                                             |

## Layout

```
src/app/
  core/        navbar, footer, WhatsApp button, site config, app-wide services
  shared/      reusable UI (banner, FAQ list, booking button) and models
  features/    one folder per page area: home, about, services, not-found
```

## Common changes

- **Phone, email, address, social or booking links:** `src/app/core/config/site.config.ts`.
- **Add or edit a service:** add an entry to `src/app/features/services/services.data.ts` and put
  its image in `src/assets/images/services/`. The page, menu item and sitemap entry follow.

## Deployment

A push to `main` runs the checks, builds, and copies `dist/phoenix/` to `~/public_html/` over SCP
(`.github/workflows/main.yaml`). Pull requests run the checks only.

The server serves the site from `dist/phoenix/browser/`. The rewrite rules that do this live on the
server, not in this repository.
