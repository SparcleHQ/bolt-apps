# Share-Safe Scrub

Paste a log, `.env` or URL, copy back a masked version that is safer to
share in an AI chat, ticket or group chat. For anyone who shares debug
output; it saves hunting secrets by hand. Tier 2 transforms: reads
launcher input, copies the result to your clipboard, nothing leaves
your machine.

| Utility | Masks |
|---|---|
| `=scrublog` | Bearer values, JWTs, `sk-`/`ghp_`/`github_pat_` tokens, AWS key ids, private key blocks, URL userinfo, grouped card numbers, labelled SSN/phone, `api_key=` style values, emails, home paths (Linux, macOS, Windows), IPv4 |
| `=scrubenv` | Every `.env` value, keys kept |
| `=scruburl` | Token-like query values and `user:pass@` userinfo |

Examples:

- `=scrublog`: `user asha@example.com Bearer abc123` becomes
  `user [email] Bearer [redacted]`
- `=scrubenv`: `DATABASE_URL=postgres://x` becomes
  `DATABASE_URL=[redacted]`
- `=scruburl`: `https://example.com/p?token=abc&page=2` becomes
  `https://example.com/p?token=[redacted]&page=2`

Best effort only. This is not an egress guard and does not replace
Boltex DLP masking: a secret in an unknown shape passes through, and
grouped numbers with a card prefix may be masked by mistake. Bare hex or
base64 blobs are deliberately left alone: they are usually checksums or
ids a debug log needs, so mask those by hand if they are secrets. Read the
output once before sending. Twenty-six exact-output tests cover each
pattern plus clean text left untouched.
