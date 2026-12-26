# Stripe (`=stripe-billing`)

Read-only Stripe revenue and billing cockpit for Boltex by Sparcle (independent integration, not endorsed by Stripe).

## Example

Input: `=stripe-billing charges failed`

Output: KPI tiles (`Succeeded`, `Failed`) plus a filtered table and launcher list of failed charges with one-keystroke Open and Copy actions.

## Views

- `=stripe-billing`: two-tab overview (`Pulse` KPI tiles and recent balance breakdown; `Alerts` action queue and charge status chart; Boltex 0.1.185+).
- Drill views: `charges`, `subscriptions`, `payouts`, `disputes`, `customers`.

## Setup

1. Install `stripe.boltpack` in Boltex (`Settings -> Bolt Apps`) and approve it.
2. Preview synthetic sample data (**Northstar Labs**, **Harbor Systems**) right away.
3. In Stripe (`Developers -> API keys`), create a **Restricted key** (`rk_live_...`) with **Read** access only to Balance, Charges, Subscriptions, Payouts, Disputes, and Customers.
4. Paste it into `=stripe-billing` Settings -> **Stripe Restricted API Key** (`BOLT_VAULT_STRIPE_API_KEY`).

## Permissions in plain words

Runs Python to send read-only HTTP `GET` requests directly to `https://api.stripe.com` with redirects disabled (no write, refund, or transfer calls). Stores a short local response cache in `BOLT_APP_DATA_DIR` (or `~/.cache/bolt-stripe` / `%LOCALAPPDATA%\\bolt-stripe`), never the key.
