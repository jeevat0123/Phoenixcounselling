# Phoenix Counselling website

Angular 20 marketing site for a counselling practice in Chennai, prerendered to static HTML.
There is no backend or database.

Read [docs/README.md](docs/README.md) first; it says which document covers what.

## Commands (Node 22, see `.nvmrc`)

`npm start` · `npm run build` · `npm run test:ci` · `npm run lint` · `npm run format`

## Rules

- Do not push without being asked: a push to `main` deploys to the live site.
- Do not change service slugs: they are public URLs.
- Page text belongs in the data files, business details in `src/app/core/config/site.config.ts`.
- Keep the Google Tag Manager snippets in `src/index.html`.
- Before finishing a change, run `format:check`, `lint`, `test:ci` and `build`.
- Update the matching file in `docs/` when behaviour or structure changes.
