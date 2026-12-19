# CI Log Triage

Type `=ci-log-triage` in the Boltex launcher and paste a raw CI build log to get deduplicated failure lines with timestamps, tokens, credentials, internal URLs, and emails scrubbed on-device.

- **Who it is for:** engineers, SREs, and maintainers turning broken CI logs into GitHub issues.
- **What it saves:** manual scrolling through long logs and manual redaction before pasting stack traces into public or team trackers.
- **Kind:** launcher utility, pure `runtime: transform` with GitHub Actions run URL recognizer (tier 2, runs strictly inside Boltex).
- **Permissions:** reads what you type or paste into the launcher (`reads_launcher_input`) and copies the sanitized result to your clipboard (`copies_to_clipboard`). No commands, no network, no files.

## Sample

Input:

```
2026-12-17T09:10:01Z INFO checkout complete
2026-12-17T09:10:02Z ERROR request failed with Bearer tok-demo-9876543210 for alice@example.com
2026-12-17T09:10:04Z ERROR request failed with Bearer tok-demo-9876543210 for alice@example.com
2026-12-17T09:10:05Z FATAL auth key sk-demo-0123456789abcdefghij rejected with api_key=demo_99887766
```

Result:

```
ERROR request failed with Bearer [REDACTED_TOKEN] for [REDACTED_EMAIL]
FATAL auth key [REDACTED_SECRET] rejected with [REDACTED_CREDENTIAL]
```
