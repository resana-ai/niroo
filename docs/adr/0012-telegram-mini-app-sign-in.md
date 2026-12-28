# 0012. Opening Niroo inside Telegram as a Mini App

- Status: Accepted
- Date: 2026-10-21

## Context

Owners live in their messenger. Approval cards and shortlists already reach them in the bot, but "Edit on the web" and "Full profiles" opened a browser where they had to sign in again with an SMS code. The product spec lists opening `niroo-web` inside Bale and Telegram as a Mini App after the MVP, signed in from the messenger's launch data.

## Decision

- On Telegram, when the site is served over https, the chat service turns owner card links to our own pages into `web_app` buttons that open `/mini?to=<path>`. Bale keeps ordinary links: its Mini App launch protocol could not be checked against Bale's own documentation, so we do not assume it matches Telegram's.
- The `/mini` page reads Telegram's launch data from the URL fragment (`tgWebAppData`, as Telegram's own script does) and posts it to the web server. No third-party script is loaded, so the nonce Content-Security-Policy stays as it is.
- The identity service checks the launch data with the bot token, exactly as Telegram documents: `HMAC-SHA256(key=HMAC-SHA256("WebAppData", bot_token), data_check_string)`, compared in constant time, and refuses data older than an hour. An unset or empty token disables the check entirely.
- A valid launch is exchanged for the usual owner tokens through an extension grant, `urn:niroo:params:oauth:grant-type:mini-app`, only when that Telegram account is already linked to a Niroo user. The first time, the owner signs in once with their phone; the web app then links the Telegram account to them (`POST /v1/messenger-accounts`), and every later launch signs in directly. Accounts linked through the bot's contact-sharing login work the same way.
- The `to` path is limited to the owner's own pages (`/hires`, `/candidates`, `/approvals`, `/activity`, `/settings`); anything else falls back to `/approvals`.

## Consequences

- Telegram's web client embeds Mini Apps in a frame, which `frame-ancestors 'none'` and `SameSite=Lax` cookies do not allow; the phone and desktop apps open them as their own view and work. Owners on Telegram Web keep the browser link.
- The identity service now needs the Telegram bot token (`NIROO_IDENTITY_TELEGRAM_BOT_TOKEN`) in addition to the chat service; both are rotated together.
- Launch data is a bearer credential for an hour. It travels only over https to our own origin and is never logged.
