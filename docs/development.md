# Development

## Setup

Node 22 is required. With nvm:

```bash
nvm install      # reads .nvmrc
npm ci
npm start        # http://localhost:4200
```

The records area at <http://localhost:4200/admin> also needs its API: see
[admin/README.md](admin/README.md).

## Commands

| Command                | What it does                                    |
| ---------------------- | ----------------------------------------------- |
| `npm start`            | Dev server with reload                          |
| `npm run build`        | Production build, prerender, then `sitemap.xml` |
| `npm run watch`        | Rebuild a development build on change           |
| `npm test`             | Tests, watching                                 |
| `npm run test:ci`      | Tests once, headless Chrome                     |
| `npm run lint`         | ESLint, including template accessibility rules  |
| `npm run format`       | Prettier, writes changes                        |
| `npm run format:check` | Prettier, check only                            |

Before committing: `format:check`, `lint`, `test:ci`, `build`. The deploy workflow runs the same.

## Conventions

- Standalone components, `ChangeDetectionStrategy.OnPush`, `inject()`, `input()`.
- Built-in control flow (`@for`, `@if`, `@switch`).
- Internal links use `routerLink`, never a plain `href`.
- Booking buttons use `<app-booking-button>`.
- Files are `<name>.component.ts`; page components are `<name>-page.component.ts`.

## Tests

`app.routes.spec.ts` renders every public route, checks its `<h1>`, and checks that slugs are unique.
There are no visual or end-to-end tests in the repository. For layout changes, check the widths listed in [styling.md](styling.md).

## Troubleshooting

| Symptom                                    | Cause and fix                                         |
| ------------------------------------------ | ----------------------------------------------------- |
| Angular CLI rejects the Node version       | Using an older Node. Run `nvm use`.                   |
| Tests say Chrome cannot be found           | Set `CHROME_BIN`, e.g. `/usr/bin/google-chrome`.      |
| New page is missing from the built site    | Not listed in `app.routes.server.ts`.                 |
| Build fails with `window is not defined`   | Browser-only code ran during prerender.               |
| Side menu stays open after clicking a link | The link lacks `data-bs-dismiss="offcanvas"`.         |
| Port 4200 is busy                          | Stop the other server, or `npm start -- --port 4300`. |
