# Link Cleaner

Type `=cleanlink` in the Boltex launcher and paste a link, or a whole message with links in it. Copy it back with the tracking parameters stripped out. Everything runs on this device: no network, no commands, no files.

- **Who it is for:** anyone who shares links in chat, tickets or posts.
- **What it saves:** hand-editing `utm_*` tags and click ids (`fbclid`, `gclid`, `msclkid`, `mc_eid`, `igshid` and friends) out of every link, and the small privacy leak of telling the next site where you clicked from.
- **Kind:** paste parser, pure transform (tier 2, acts inside Boltex).
- **Permissions:** reads what you type or paste into the launcher; copies its result to your clipboard.

## Sample

Input:

```
https://example.com/item?utm_source=ad&sku=ACME-123&fbclid=AbC123
```

Result:

```
https://example.com/item?sku=ACME-123
```

Useful parameters (`id`, `sku`, `lang`, `q`, `page`) and `#fragments` are kept. A link with no tracking tags comes back unchanged.

## Tests

Six checks: utm tags stripped with the useful parameter kept, tracking tag first, only tracking tags with a fragment, every link inside a pasted message, a clean link left alone, and the recognizer that offers the app when a tracked link is pasted.
