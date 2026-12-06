# Architecture

## Folders

```
src/
  index.html               page shell and Google Tag Manager
  main.ts, main.server.ts  browser and prerender entry points
  styles/_colors.css       colour palette
  styles.css               global styles
  assets/images/           WebP images, grouped by page area
  app/
    app.component.ts       just a <router-outlet>
    app.routes.ts          all routes
    app.routes.server.ts   which routes are prerendered
    app.config.ts          application providers
    app.routes.spec.ts     route tests
    core/                  used once, app-wide
      config/site.config.ts
      layout/              public-layout, navbar, service-menu, footer, whatsapp-button
      services/            calendly, script-loader, seo-title.strategy
    shared/                reusable by any page
      models/faq.model.ts
      ui/                  booking-button, faq-list, page-banner
    features/              one folder per page area
      home/  about/  services/  not-found/
      admin/               private records area at /admin (docs/admin/ui.md)
public/                    copied to the site root: favicon.png, robots.txt
scripts/generate-sitemap.mjs
```

Dependency direction: `features` use `shared` and `core`. One exception: the navbar in `core`
imports `SERVICES` from `features/services` to build the menu.

## Routes

| URL                | Component               | Notes                        |
| ------------------ | ----------------------- | ---------------------------- |
| `/`                | `HomePageComponent`     | loads the reviews widget     |
| `/about`           | `AboutPageComponent`    | static template              |
| `/services/<slug>` | `ServicePageComponent`  | one component, ten routes    |
| anything else      | `NotFoundPageComponent` | rendered in the browser only |

These pages sit inside `PublicLayoutComponent` (navbar, footer, WhatsApp button). `/admin` is
outside it, is rendered in the browser only, and is missing from the production build.

Slugs: `individualcounselling`, `couplecounselling`, `familytherapy`, `adolescentcounselling`,
`grouptherapy`, `hypnotherapy`, `epa`, `trainingsandworkshops`, `mentalhealthadvocacy`,
`onlinecounselling`.

All pages are lazy loaded with `loadComponent`.

## How a service page is built

```
services.data.ts  (SERVICES: ServiceContent[])
   ├─> services.routes.ts       one route each: title, description, data.service
   ├─> app.routes.server.ts     prerender entry each
   ├─> service-menu.component   menu item each
   └─> app.routes.spec.ts       test each
route data.service
   └─> ServicePageComponent     input `service`, bound by withComponentInputBinding()
          ├─ PageBanner      title (adds "at Chennai") and bannerText
          ├─ intro block     image and intro
          ├─ "What happens"  whatHappens
          ├─ BenefitList     benefits
          ├─ BookingButton
          └─ FaqList         faqs
```

The types are in `features/services/service.model.ts`. `benefits` is a list of blocks:

| `kind`      | Fields                      | Renders as                                  |
| ----------- | --------------------------- | ------------------------------------------- |
| `heading`   | `text`                      | `<h4>`                                      |
| `paragraph` | `content: TextRun[]`        | `<p>`; `{ strong: '...' }` runs highlighted |
| `list`      | `items: { title?, text }[]` | bulleted list, with bold titles if given    |

In a list, the first item's `title` decides the text size of the whole list, so give every item a
title or none of them.

## App-wide behaviour

**SEO** (`core/services/seo-title.strategy.ts`): a custom `TitleStrategy`. On every navigation it
sets the title, description, canonical URL and Open Graph tags from the route's `title` and
`data.description`, falling back to the defaults in `site.config.ts`. A service's description is
the first sentence of its `intro`.

**Third-party scripts** (`core/services/script-loader.service.ts`): loads a script or stylesheet
once. A failed script can be retried.

| Service            | Loaded                      | Where it is configured             |
| ------------------ | --------------------------- | ---------------------------------- |
| Calendly booking   | on the first booking click  | `SITE.calendly`, `CalendlyService` |
| Elfsight reviews   | after the home page renders | `SITE.elfsightWidgetClass`         |
| Google Tag Manager | all pages but `/admin`      | `src/index.html`, `GTM-PMS9MXF7`   |
| WhatsApp           | plain link                  | `SITE.whatsappUrl`                 |
| Google Fonts       | Roboto, imported in CSS     | `src/styles.css`                   |

If Calendly cannot load, the visitor is sent to the booking URL instead.

**Bootstrap JavaScript** is a global script (`angular.json`). The menu dropdowns, side menu and
FAQ accordions work through `data-bs-*` attributes. Links inside the side menu carry
`data-bs-dismiss="offcanvas"` so that it closes on navigation.

## Prerendering rules

Components also run in Node during the build, so:

- Do not touch `window` or `document` directly in constructors or lifecycle hooks. Inject
  `DOCUMENT`, or use `afterNextRender` for browser-only work.
- Write valid HTML (for example, no `<ul>` inside `<p>`), or hydration fails in the browser.

## Known constraints

- `FaqListComponent` builds element ids from the position (`faq-0`, `faq-1`), so use it only once
  per page.
- The home page "What we do" cards come from `OFFERINGS` in `home.data.ts`, separately from
  `SERVICES`, and are not links.
