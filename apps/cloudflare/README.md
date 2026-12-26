# Cloudflare (`=cloudflare`)

Read-only Cloudflare edge, DNS, SSL/TLS, and Workers cockpit for Boltex by Sparcle (independent integration, not endorsed by Cloudflare).

## Example

Input: `=cloudflare dns txt`

Output: KPI tiles (`Records`, `Proxied`) plus a filtered table and launcher list of matching DNS records with one-keystroke Open and Copy actions.

## Views

- `=cloudflare`: two-tab overview (`Zones` health tiles and domain status table; `Edge` alerts and DNS record type chart; Boltex 0.1.185+).
- Drill views: `zones`, `dns`, `ssl`, `workers`.

## Setup

1. Install `cloudflare.boltpack` in Boltex (`Settings -> Bolt Apps`) and approve it.
2. Preview synthetic **acme-demo.example** sample data right away.
3. In Cloudflare (`My Profile -> API Tokens`), create a custom token with **Read** access for Zone, DNS, Zone Settings, and (optional) Workers Scripts.
4. Paste it into `=cloudflare` Settings -> **Cloudflare API Token** (`BOLT_VAULT_CLOUDFLARE_API_TOKEN`).

## Permissions in plain words

Runs Python to send read-only HTTP `GET` requests directly to `https://api.cloudflare.com` with redirects disabled (no DNS or config writes). Stores a short local response cache in `BOLT_APP_DATA_DIR` (or `~/.cache/bolt-cloudflare` / `%LOCALAPPDATA%\\bolt-cloudflare`), never the token.
