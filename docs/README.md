# Project documentation

Website of **Phoenix Psychological Services**, the counselling practice of Uma Maheswari in
Chennai: <http://phoenixcounselling.in>.

It is a content site: a home page, an About page, ten service pages and a "not found" page. There
is no backend, database or login. Booking, reviews, chat and analytics are third-party services.

| Document                                   | Read it when you need to                                  |
| ------------------------------------------ | --------------------------------------------------------- |
| [architecture.md](architecture.md)         | understand how the code fits together                     |
| [content-guide.md](content-guide.md)       | change text, images, contact details, or add a page       |
| [styling.md](styling.md)                   | change how something looks, or debug layout               |
| [development.md](development.md)           | set up, run, test, or fix a local problem                 |
| [deployment.md](deployment.md)             | release the site, or understand the server                |
| [history-and-todo.md](history-and-todo.md) | know why things are this way and what is still unfinished |

## Admin app

The private client records app has its own documents: [admin/README.md](admin/README.md).

## Quick facts

| Item         | Value                                                      |
| ------------ | ---------------------------------------------------------- |
| Framework    | Angular 20, standalone components, `OnPush`, signal inputs |
| Rendering    | Prerendered at build time (`outputMode: "static"`)         |
| UI library   | Bootstrap 5.2 (CSS and JavaScript) and Bootstrap Icons     |
| Node         | 22 (`.nvmrc`)                                              |
| Tests        | Karma and Jasmine, headless Chrome                         |
| Build output | `dist/phoenix/browser/`                                    |
| Hosting      | GoDaddy (Apache), copied over SCP by GitHub Actions        |

## Where to find things

| I want to change...               | File                                               |
| --------------------------------- | -------------------------------------------------- |
| Phone, email, address, links      | `src/app/core/config/site.config.ts`               |
| A service page's text or FAQs     | `src/app/features/services/services.data.ts`       |
| Home page lists and FAQs          | `src/app/features/home/home.data.ts`               |
| Home page headings and paragraphs | `src/app/features/home/home-page.component.html`   |
| About page                        | `src/app/features/about/about-page.component.html` |
| Menu                              | `src/app/core/layout/navbar.component.html`        |
| Footer                            | `src/app/core/layout/footer.component.html`        |
| Colours                           | `src/styles/_colors.css`                           |
| Shared styles                     | `src/styles.css`                                   |
| Analytics tag                     | `src/index.html`                                   |
