# Admin screens

The web app in `admin-web/`: Angular 20, standalone `OnPush` components and signals, `@angular/cdk`
for accessibility helpers, no CSS framework. Same conventions as the public site
([development.md](../development.md)).

## Run it

Start the API first ([README.md](README.md)), then, from `admin-web/` with Node 22:

```bash
npm ci
npm start        # http://localhost:4300
```

The dev server passes `/api` to `http://127.0.0.1:8000` (`proxy.conf.json`), so the app and the API
are one origin. It listens on this computer only; using it from a phone needs hosting with HTTPS
(a later phase). Checks: `npm run format:check`, `npm run lint`, `npm run test:ci`, `npm run build`.

## Layout rules

- Phone first. Under 992 px the navigation is a bar along the bottom; from 992 px it is a sidebar.
- Text is at least 16 px in inputs; anything tapped is at least 44 px high.
- Colours come from `src/styles/_colors.css`, copied from the public site. Orange buttons carry
  black text for contrast.
- Plain words. Errors say what happened and what to do.

## Screens built

| Address            | Screen                                                                           |
| ------------------ | -------------------------------------------------------------------------------- |
| `/login`           | Email and password                                                               |
| `/mfa`             | Authenticator or recovery code, "trust this device"                              |
| `/mfa/setup`       | First sign-in: QR code, typed key, confirm, then the recovery codes (shown once) |
| `/change-password` | Required after a temporary password                                              |
| `/`                | Today: next session, today's list, "Needs attention"                             |
| `/clients`         | List with search and filter chips; on a laptop it stays beside the open file     |
| `/clients/new`     | Name and phone, with "Add more details" for the rest                             |
| `/clients/:id`     | Call and WhatsApp; Overview, Sessions, Notes, Details (edit, close, reopen)      |
| `/more`            | Profile, privacy mode, password, trusted devices, sign out                       |

Session and note screens with the add button arrive in step 9, so for now sessions can only be
looked at and the Notes tab is empty. Account and access log screens arrive in step 10. Permanent
deletion of a client has no button; it is possible only through the API, by the admin.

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
| `core/privacy.service.ts` | Privacy mode blurs elements with class `client-name`; the page blurs while its tab is hidden  |
| `core/toast.service.ts`   | Short messages with an optional undo                                                          |

## Privacy rules

- No service worker. Nothing about clients or accounts goes into `localStorage`, `sessionStorage`
  or IndexedDB. The one saved value is the privacy mode switch.
- No outside requests: no web fonts, analytics or CDNs. The QR code is drawn in the browser.
- Put `class="client-name"` on every element that shows a client's name.
