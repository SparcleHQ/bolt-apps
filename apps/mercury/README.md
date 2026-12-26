# Mercury (`=mercury`)

Read-only Mercury banking cockpit for Boltex by Sparcle (independent integration, not endorsed by Mercury).

## Example

Input: `=mercury transactions pending`

Output: KPI tiles (`Inflow`, `Outflow`) plus a filtered table and launcher list of pending transactions with one-keystroke Open and Copy actions.

## Views

- `=mercury`: two-tab overview (`Cash` runway tiles and accounts summary; `Flow` burn alerts and account balance chart; Boltex 0.1.185+).
- Drill views: `accounts`, `transactions`, `treasury`, `cards`.

## Setup

1. Install `mercury.boltpack` in Boltex (`Settings -> Bolt Apps`) and approve it.
2. Preview synthetic sample banking data (**Ops Checking**, **Northstar Labs**) right away.
3. In Mercury (`Settings -> API Tokens`), create a **Read Only** token.
4. Paste it into `=mercury` Settings -> **Mercury Read-Only API Token** (`BOLT_VAULT_MERCURY_API_TOKEN`).

## Permissions in plain words

Runs Python to send read-only HTTP `GET` requests directly to `https://api.mercury.com` with redirects disabled (no transfers or writes). Masks account and card numbers to the last 4 digits only and never emits routing numbers. Stores a short local response cache in `BOLT_APP_DATA_DIR` (or `~/.cache/bolt-mercury` / `%LOCALAPPDATA%\\bolt-mercury`), never the token.
