# History and open items

## Refactor, December 2026 (branch `refactor/cleanup`)

Before: Angular 17, ten copied service page components with benefits stored as HTML strings, full
page reloads on every link, no prerendering, inline styles, 11 MB of images.

Done: upgrade to Angular 20; `core` / `shared` / `features` layout; one data-driven service page;
Angular routing; prerendering and per-page SEO; WebP images; ESLint, Prettier and route tests; new
deploy workflow. The Express server (`server.ts`) was removed because the output is static.

Visible changes: "Our service's" became "Our services", "FRUITFULL" became "FRUITFUL", and a "not
found" page was added. Screenshots of the twelve original pages were compared at desktop and
mobile widths; differences were small spacing and icon rendering ones.

Google Tag Manager had been lost from the source during the earlier move to Angular while still
running on the live site. It was restored to `src/index.html`; keep it there.

The original code is on the `main` and `angualr-migration` branches, as committed before the
refactor.

## Responsive redesign, December 2026

After the refactor, the layout was rebuilt mobile first (see [styling.md](styling.md)). This
changed the look on purpose: fluid text sizes, a header with all links from 992px, a booking button
in the header at every width, a vertical "How we work" list on phones, and stacked footer contacts.

## Open items

| Item                        | Detail                                                                                                                                                   |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Booking account             | The home "young minds" button uses `uma_phoenix_counselling`; others use `phoenix_counselling`. The owner needs to confirm (`TODO` in `site.config.ts`). |
| Server rules                | See the checks in [deployment.md](deployment.md).                                                                                                        |
| HTTPS                       | Enable SSL on GoDaddy, then update the site URL in all three places.                                                                                     |
| Third-party widgets         | Calendly, Elfsight and Tag Manager were blocked or faked in testing; verify them for real.                                                               |
| Development vulnerabilities | `npm audit` reported 34 in development tools and none in production dependencies (December 2026).                                                        |
| Bootstrap JavaScript        | Could be replaced by small Angular components.                                                                                                           |
| Images                      | `NgOptimizedImage` and explicit dimensions are not used yet.                                                                                             |
| Content wording             | Some service text has grammar and spelling slips; changes need the owner's approval.                                                                     |
