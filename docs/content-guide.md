# Content guide

## Business details

Edit `src/app/core/config/site.config.ts`: name, phones, email, address, social links, WhatsApp,
blog URL, MSME number, booking URLs, default page title and description.

The site URL is written in three places. Change all of them together:
`SITE.url`, `public/robots.txt`, `scripts/generate-sitemap.mjs`.

## Edit a service page

Find its entry by `slug` in `src/app/features/services/services.data.ts`.

## Add a service

1. Put a WebP image in `src/assets/images/services/`, named in kebab-case.
2. Add an entry to `SERVICES`. Its position sets the menu order.

```ts
{
  slug: 'griefcounselling',
  menuLabel: 'Grief counselling',
  title: 'Grief Counselling', // the banner adds "at Chennai"
  bannerText: 'Short line under the banner title.',
  intro: 'First sentence becomes the search description. More text.',
  image: 'assets/images/services/grief-counselling.webp',
  whatHappens: 'What a session involves.',
  benefits: [
    { kind: 'list', items: [{ title: 'Support', text: 'A space to talk.' }] },
    { kind: 'paragraph', content: ['Plain text and ', { strong: 'highlighted text' }, '.'] },
  ],
  faqs: [{ question: 'How long is a session?', answer: '...' }],
}
```

The route, menu item, prerendered page, sitemap entry and test are created from this entry.

## Add a standalone page

1. Create `src/app/features/<name>/<name>-page.component.ts`.
2. Add a route to `app.routes.ts`, above `**`, with `title` and `data.description`.
3. Add `{ path: '<name>', renderMode: RenderMode.Prerender }` to `app.routes.server.ts`.
4. Add a menu link in `navbar.component.html`, with `data-bs-dismiss="offcanvas"`.
5. Add its URL and `<h1>` text to `app.routes.spec.ts`.

## Changing headings

`app.routes.spec.ts` checks the `<h1>` of each page. If you change the home heading ("Top
Therapists in Chennai..."), the About heading ("Best Therapist In Chennai") or the "Page not
found" heading, update the test too. Keep one `<h1>` per page.

## Images

- WebP, kebab-case, no spaces, under `src/assets/images/<area>/`.
- Layout depends partly on the image's own pixel size, so keep similar dimensions when replacing.
- Add `loading="lazy"` to images below the first screen, and meaningful `alt` text (empty for
  decoration).
