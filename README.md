# Traccar Share Manager

A small self-hosted sidecar for [Traccar](https://www.traccar.org/) that creates and manages web share links.

Traccar's share link is a JWT returned only once, when the share is created. The Traccar UI does not list existing share links. This sidecar stores the token/link, lists active shares, prevents a second active share for the same device, and revokes shares by deleting the temporary Traccar share user.

## Features

- List Traccar devices
- Create a share with a configurable validity (1 hour default)
- Store the link/token in SQLite so it can be copied again
- Only one active share per device
- Revoke a share (deletes the temporary Traccar user)
- Basic auth / HTTPS through your reverse proxy
- Docker Compose
- Independent of the Traccar image: Traccar updates do not replace the sidecar

## Architecture

- Flask + SQLite
- Traccar admin API:
  - `POST /api/session`
  - `GET /api/devices`
  - `POST /api/share/device`
  - `DELETE /api/users/{id}`
- The sidecar runs next to Traccar and is served behind your existing reverse proxy.

## Quick start

1. Create `.env` from `.env.example`:

   ```sh
   cp .env.example .env
   ```

2. Fill in:

   - `TRACCAR_URL`: internal Traccar URL, e.g. `http://traccar:8082`
   - `TRACCAR_EMAIL`, `TRACCAR_PASSWORD`: Traccar admin credentials
   - `TRACCAR_PUBLIC_URL`: public Traccar base URL, e.g. `https://traccar.example.com`
   - `SHARE_MANAGER_PASSWORD`: password for the sidecar UI/API
   - `DATABASE_PATH`: `/data/shares.sqlite3`
   - `DEFAULT_HOURS`, `MAX_HOURS`

3. Make sure the sidecar and Traccar share a Docker network (for example `caddy_net`).

4. Start it:

   ```sh
   docker compose up -d --build
   ```

5. Add the Caddy snippet inside the Traccar site block, before the catch-all `reverse_proxy`:

   ```caddyfile
   handle /share-manager/* {
       uri strip_prefix /share-manager
       reverse_proxy share-manager:8090
   }
   ```

6. Reload Caddy and open `https://traccar.example.com/share-manager`.

## Important

- Use the share manager to create shares. Shares created directly in the Traccar UI are not known to the manager; Traccar's API returns 409 for a second share and the token from the UI cannot be recovered here.
- Revoking deletes the temporary Traccar user; the link stops working.
- Treat share links as secrets: they are bearer tokens.
- The sidecar needs Traccar admin credentials; keep `.env` private.
- The SQLite database contains the share tokens/links; keep the volume private and back it up if needed.
- Traccar API changes may require small updates; the sidecar is independent of the Traccar image.

## API

- `GET /health`
- `GET /api/devices`
- `GET /api/shares`
- `POST /api/shares` with `{ "device_id": 1, "hours": 1 }`
- `DELETE /api/shares/{id}`

## License

MIT
