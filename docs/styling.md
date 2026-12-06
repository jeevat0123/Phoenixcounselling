# Styling

## Load order

Bootstrap CSS, Bootstrap Icons, then `src/styles.css` (set in `angular.json`). `src/styles.css` imports
the palette, `src/styles/_colors.css`, on its first lines. Component styles are scoped to their
component.

A running dev server does not re-read `angular.json`: restart `npm start` after editing it.

## Where a style belongs

- Used by one component: that component's stylesheet.
- Used by several pages: `src/styles.css`.
- Avoid inline `style` attributes and `!important`.

## Colour palette (`src/styles/_colors.css`)

Every colour the site's own styles use is defined in this file. Use `var(--color-...)` elsewhere;
if you need a new colour, add a token here. Bootstrap's own colours are not mapped to these.

| Token                      | Value              | Used for                      |
| -------------------------- | ------------------ | ----------------------------- |
| `--color-primary`          | `#e27a11`          | buttons, icons, process steps |
| `--color-sage`             | `#bbd5b9`          | menus, borders, MSME tag      |
| `--color-sage-soft`        | `#c1d9c0`          | stats panel, FAQ answers      |
| `--color-green`            | `rgb(44,112,44)`   | "Read More" button, divider   |
| `--color-green-dark`       | `#40663d`          | `<strong>` text               |
| `--color-page`             | `rgb(255,245,233)` | page, navbar, banner          |
| `--color-card`             | `antiquewhite`     | home page cards               |
| `--color-banner-tint`      | `#fbd9ac21`        | rounded tint on banners       |
| `--color-text`             | `black`            | headings and text             |
| `--color-text-muted`       | `#999`             | body default                  |
| `--color-text-subtle`      | `#555`             | secondary text under `/admin` |
| `--color-text-inverse`     | `white`            | text on coloured backgrounds  |
| `--color-line`             | `#ccc`             | process step lines            |
| `--color-shadow`           | `#999`             | WhatsApp button shadow        |
| `--color-success-line`     | `#4bb543`          | completed step lines          |
| `--color-faq-border`       | `green`            | FAQ answer border             |
| `--color-danger`           | `#b42318`          | risk concern under `/admin`   |
| `--color-check`            | `#4caf50`          | benefits check mark           |
| `--color-check-background` | `#c8e6c9`          | benefits check mark circle    |
| `--color-whatsapp`         | `#25d366`          | WhatsApp button               |

The records area under `/admin` shares these and Bootstrap; its own classes are in
`features/admin/admin-root.component.css` ([admin/ui.md](admin/ui.md)).

## Responsive layout

Styles are written mobile first and use Bootstrap's breakpoints. Base rules target phones;
`min-width` media queries add the larger layouts.

| Element                  | Below 576px         | 576 to 991px          | 992px and up               |
| ------------------------ | ------------------- | --------------------- | -------------------------- |
| Header                   | logo, book, menu    | plus MSME number      | logo, links, book; no menu |
| Text beside illustration | illustration on top | illustration on top   | side by side               |
| "How we work"            | vertical list       | horizontal            | horizontal                 |
| "What we do" cards       | 1 per row           | 2 per row             | 3 per row                  |
| Home statistics          | 2 per row           | 2 per row             | 4 per row                  |
| "Young minds" card       | stacked             | side by side from 768 | side by side               |
| MSME number              | in the footer       | in the header         | in the header              |

- The About page decoration appears only from 1200px, where there is free space for it.
- Footer contacts stack below 768px.

### Shared classes (`src/styles.css`)

- `--font-body`, `--font-title`, `--font-heading`, `--space-section`: fluid sizes made with
  `clamp()`. Use them instead of fixed pixel sizes.
- `.container.wide`: full width on small screens, 80% (at most 1320px) from 992px.
- `.split` with `.split-art`: text beside an illustration. Put the image column first in the markup
  with `order-lg-last`, and render the image once.

### Checking a layout change

Look at 320, 390, 768, 992, 1280 and 1920px. No page should scroll sideways, and buttons and menu
items should stay at least 44px high where they are tapped.

## Gotchas

- Image URLs in `src/styles.css` are written `url('assets/...')`. In component stylesheets they are
  written `url('/assets/...')`.
- The production build limits one component stylesheet to 4 kB (warning) and 8 kB (error), and
  the initial bundle to 800 kB and 1 MB.
- A custom element is inline by default. Add `:host { display: block; }` when it wraps a section.
