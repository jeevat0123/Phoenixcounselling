# Deployment

## Workflow (`.github/workflows/main.yaml`)

- Pull requests: `npm ci`, format check, lint, tests, build.
- Push to `main`: the same, then copies `dist/phoenix/` to `~/public_html/` with SCP.

Repository secrets used: `HOST`, `USERNAME`, `PORT`, `KEY`, `SSH_PASS_PHRASE`.

This version of the workflow has not yet been run.

A second workflow, `admin.yaml`, runs checks for the records app on pull requests that touch it.
It deploys nothing.

## Build output

```
dist/phoenix/
  prerendered-routes.json
  browser/
    index.html                  home, prerendered
    about/index.html
    services/<slug>/index.html
    index.csr.html              empty shell for client-side rendering
    sitemap.xml, robots.txt, favicon.png, assets/, *.js, *.css
```

## Server (observed from outside on 2026-12-06)

- Apache on GoDaddy.
- `/` and `/dist/phoenix/browser/` served the same files, so a rewrite rule on the server maps the
  site root to the build folder. That rule is not in this repository; do not assume its details.
- `https://` did not respond. The site was reachable over `http://` only.
- `robots.txt` at the root was a UTF-16 file dated November 2024.
- SCP copies files over the old ones and does not delete, so old hashed bundles remain.

## Check on the server before the first release of the refactor

1. `/services/epa` serves `services/epa/index.html`, not the home page.
2. Unknown URLs fall back to `index.csr.html`. Falling back to the prerendered home page would
   show home content while the app starts.
3. `/sitemap.xml` and `/robots.txt` return the new files.

## After release

- Open the home page, a service page directly by URL, and `/about`.
- Test a booking button, the reviews widget and the side menu.
- In Google Tag Manager preview, confirm page views fire when moving between pages. Pages no longer
  reload, so a History Change trigger is needed.

## Rollback

Revert the commit on `main` and push; the workflow redeploys.
