# Share-Safe Scrub

Type `=scrublog`, `=scrubenv` or `=scruburl` in the Bolt launcher and paste.
Copy a masked version that is safer to share in an AI chat, a ticket or a
group chat.

- **Who it is for:** anyone about to paste a log, a `.env` file or a URL
  somewhere other people (or a cloud model) will read it.
- **What it saves:** manually hunting emails, tokens, home paths, IP
  addresses and secret query parameters before sharing.
- **Kind:** three paste parsers, pure transforms (tier 2, act inside Bolt).
- **Permissions:** reads what you type or paste into the launcher; copies
  its result to your clipboard. Nothing leaves your machine.

## The three utilities

- `=scrublog` masks `Authorization: Bearer ...` values, common token shapes
  (`sk-...`, `ghp_...`, AWS access key ids), `api_key=` / `secret=` /
  `password=` values, email addresses, `/home/<user>` and `/Users/<user>`
  paths, and IPv4 addresses.
- `=scrubenv` keeps every key name (including `export KEY=`) and replaces
  each value with `[redacted]`, so the shape of your config stays readable.
- `=scruburl` replaces token-like query values (`token`, `api_key`, `sig`,
  `password`, ...) and strips `user:pass@` userinfo from the authority.

## Sample

Input to `=scrublog`:

```
2026-12-16 ERROR user asha@example.com from 203.0.113.7
Authorization: Bearer sk-demo-1234567890
api_key=sk-demo-abcdefghij path /home/asha/app.log
```

Result:

```
2026-12-16 ERROR user [email] from [ip]
Authorization: Bearer [redacted]
api_key=[redacted] path ~/app.log
```

## Honest limits

This is a best-effort scrubber you run on purpose before sharing. It is
**not** an egress guard and does not replace Boltex's own DLP masking: a
secret in a shape these patterns do not know will pass through unchanged.
Read the output once before you send it.

## Tests

Five exact-output checks in `bolt-app.json`: a log with an email, bearer
token, key, home path and IP; a clean log left untouched; a `.env` with
keys kept and values replaced; a URL with token query and userinfo
stripped; and a clean link left untouched.
