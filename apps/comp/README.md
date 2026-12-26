# Comp AI (`=comp`)

Live read-only Comp AI compliance cockpit inside Boltex. Summon `=comp` from anywhere to check audit readiness, frameworks, tasks, policies, controls, risks, vendors, devices, people, and your verified Trust Center URL.

## Example

Input: `=comp vendors cloud`

Output: KPI tiles (`Assessed`, `Public vendors`) plus a filtered table and launcher list matching `cloud`, with 1-keystroke Open and Copy actions.

## Views

- `=comp`: two-tab overview (`Posture` gauge, KPI tiles, frameworks; `Next up` queue, inventory chart; requires Boltex 0.1.185+).
- Drill views: `controls`, `devices`, `people`, `policies`, `risks` (donut chart, Boltex 0.1.182+), `tasks`, `vendors`.

## Setup

1. Install `comp.boltpack` in Boltex (`Settings -> Bolt Apps`) and approve it.
2. Preview synthetic **Acme Robotics Inc.** demo data out of the box.
3. Open `=comp` Settings and paste your read-only Comp AI API key into **Comp AI API Key** (`BOLT_VAULT_COMP_API_KEY`).

## Permissions in plain words

Runs Python to send read-only HTTP `GET` requests directly to `https://api.trycomp.ai` with redirects disabled (no write or upload endpoints). Stores a short local response cache in Boltex app storage (never the API key). Copies summaries or URLs when you press Enter.
