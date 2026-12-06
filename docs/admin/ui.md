# Admin screens

The records area of the website: the same Angular app as the public pages, under `/admin`, in
`src/app/features/admin/`. It uses the site's theme (logo, Roboto, colours, cream cards, green
pill buttons) on Bootstrap. Same conventions as the rest of the site
([development.md](../development.md)).

## Run it

Start the API first ([README.md](README.md)), then, from the repository root with Node 22:

```bash
npm ci
npm start        # http://localhost:4200/admin
```

The dev server passes `/api` to `http://127.0.0.1:8000` (`proxy.conf.json`), so the screens and the
API are one origin. It listens on this computer only. Checks are the site's usual four.

## Not on the live website

The production build (`npm run build`, which a push to `main` deploys) leaves the whole area out:
`angular.json` swaps `admin.mount.ts` for `admin.mount.production.ts`, so `/admin` there shows
"page not found". To check that the screens compile without the dev server, run
`npx ng build --configuration development`.

Before it is hosted, decide on the address. Serving it from the same origin as the public site
would let any script on a public page (Google Tag Manager, the reviews and booking widgets) call
the records API while someone is signed in. Give it its own subdomain, built without those
scripts.

## How it is kept apart from the public pages

| Concern        | How                                                                                                                                                          |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Navbar, footer | Public pages sit inside `core/layout/public-layout.component.ts`; `/admin` does not                                                                          |
| Analytics      | `src/index.html` does not load Google Tag Manager under `/admin`; `core/fresh-page.guard.ts` reloads the page if it was already loaded from a public address |
| Services, HTTP | Provided on the `/admin` route (`admin.providers.ts`); the public pages never create them                                                                    |
| Styles         | `admin-root.component.css`, loaded with the area; every rule starts with `app-admin-root`                                                                    |
| Code           | Lazy loaded                                                                                                                                                  |
| Search engines | `noindex` and `no-referrer` tags; not prerendered, not in the sitemap, not linked from the site                                                              |

Do not add a link from a public page into `/admin`, or a third-party script to the area.

## Layout rules

- Phone first. Under 992 px the logo is on top and the navigation along the bottom; from 992 px
  both are in a sidebar.
- Text is at least 16 px in inputs; anything tapped is at least 44 px high.
- Colours come from `src/styles/_colors.css`.
- Use Bootstrap's classes plus `btn-phoenix`, `btn-phoenix-outline`, `chip`, `field`, `check` and
  `card customCard`. A stylesheet may be at most 8 kB (warning at 4 kB).
- Plain words. Errors say what happened and what to do.

## Screens built

| Address                  | Screen                                                                           |
| ------------------------ | -------------------------------------------------------------------------------- |
| `/admin/login`           | Email and password                                                               |
| `/admin/mfa`             | Authenticator or recovery code, "trust this device"                              |
| `/admin/mfa/setup`       | First sign-in: QR code, typed key, confirm, then the recovery codes (shown once) |
| `/admin/change-password` | Required after a temporary password                                              |
| `/admin`                 | Today: next session, today's list, "Needs attention"                             |
| `/admin/clients`         | List with search and filter chips; on a laptop it stays beside the open file     |
| `/admin/clients/new`     | Name and phone, with "Add more details" for the rest                             |
| `/admin/clients/:id`     | Call and WhatsApp; Overview, Sessions, Notes, Details (edit, close, reopen)      |
| `/admin/sessions/:id`    | A session and its note: four boxes that save themselves, sign, addenda           |
| `/admin/add/note`        | Quick note: choose a client, then write                                          |
| `/admin/add/session`     | New session: choose a client, date and time                                      |
| `/admin/more/accounts`   | Admin: list, create, disable, enable, reset authenticator                        |
| `/admin/more/log`        | Admin: access log with filters, newest first; also per client from its Details   |
| `/admin/more`            | Profile, privacy mode, password, trusted devices, sign out                       |

The **Add** button (bottom bar on phones, top right on laptops) offers Quick note, New session and
New client. A client's file has New note and, on the Sessions tab, New session. Permanent deletion
of a client has no button; it is possible only through the API, by the admin. Changing someone's
role has no button either.

## Notes and sessions

- **Quick note** opens today's unsigned session of that client, if there is one that was not
  cancelled or missed. Otherwise it creates one that starts now, marked attended.
- A draft **saves itself** 2 s after typing stops, on leaving a box, when the tab is hidden and when
  the screen is left. A failed save is retried every 10 s; leaving then asks first. Nothing is kept
  in the browser, so text that never reached the server is lost if the page is closed or the
  session ends.
- If the note was saved from somewhere else, saving **stops** and the screen says so. The typed text
  stays until Reload is pressed.
- **Signing** asks for confirmation, saves first and signs exactly that version. If the session has
  begun but is still "Scheduled", it offers to mark it attended. A signed note shows as text and
  takes addenda.
- Session date, time (always Indian time), length, kind and attendance are changed from the note
  screen, signed or not.

**Closing a file** asks for a reason and offers undo for a few seconds; undo puts the earlier status
back. **Search** looks through all files, closed ones too, and ignores the chosen chip. **Editing**
sends only the fields that changed. Names and search words never appear in page addresses or titles.
WhatsApp links treat a ten-digit number without `+` as Indian. Dates show in Indian time.

## How it behaves

| Part                      | Behaviour                                                                                     |
| ------------------------- | --------------------------------------------------------------------------------------------- |
| `core/api.interceptor.ts` | Adds the CSRF header; returns to sign-in when the API says the session ended; passes `409` on |
| `core/auth.store.ts`      | Who is signed in, in memory only                                                              |
| `core/guards.ts`          | Signed in, signed out, mid sign-in, temporary password, admin                                 |
| `core/idle.service.ts`    | Warns at 13 idle minutes, signs out at 15; open tabs share activity; keeps the server told    |
| `sessions/note-draft.ts`  | Autosave, retry, conflict; one per open note                                                  |
| `core/privacy.service.ts` | Privacy mode blurs elements with class `client-name`; the area blurs while its tab is hidden  |
| `core/toast.service.ts`   | Short messages with an optional undo                                                          |

## Privacy rules

- No service worker. Nothing about clients or accounts goes into `localStorage`, `sessionStorage`
  or IndexedDB. The one saved value is the privacy mode switch.
- No analytics or third-party scripts. The one outside request is the site's font (Roboto, from
  Google Fonts), which sends nothing about the records. The QR code is drawn in the browser.
- No web manifest: the public site must not install as the records app.
- Put `class="client-name"` on every element that shows a client's name.
