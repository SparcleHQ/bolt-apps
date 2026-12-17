#!/usr/bin/env python3
"""Vault Slot Demo - verifies Bolt Vault slot injection and automatic stdout redaction."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
from typing import Any


def load_setting(name: str, default: str) -> str:
    env_key = f"BOLT_SETTING_{name.upper()}"
    direct = os.environ.get(env_key, "").strip()
    if direct:
        return direct
    raw_json = os.environ.get("BOLT_APP_SETTINGS_JSON", "").strip()
    if raw_json:
        try:
            loaded = json.loads(raw_json)
            if isinstance(loaded, dict) and loaded.get(name):
                return str(loaded[name]).strip()
        except ValueError:
            pass
    return default


def fingerprint_and_hmac(secret: str, env_name: str) -> tuple[str, str]:
    if not secret:
        return "unset", "unset"
    fp = hashlib.sha256(secret.encode("utf-8")).hexdigest()[:12]
    sig = hmac.new(
        secret.encode("utf-8"),
        f"bolt-vault-demo:{env_name}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:16]
    return fp, sig


def build_overview(env_name: str, api_token: str, signing_secret: str) -> list[dict[str, Any]]:
    api_fp, api_hmac = fingerprint_and_hmac(api_token, env_name)
    sign_fp, sign_hmac = fingerprint_and_hmac(signing_secret, env_name)
    return [
        {
            "id": "slot-api-token",
            "title": f"API Token ({env_name})",
            "subtitle": f"BOLT_VAULT_API_TOKEN - {'Injected' if api_token else 'Missing'}",
            "kpi_label": "BOLT_VAULT_API_TOKEN",
            "kpi_value": f"hmac:{api_hmac}" if api_token else "Missing",
            "kpi_note": f"SHA-256 {api_fp} ({len(api_token)} chars)" if api_token else "Configure in Settings",
            "kpi_badge": "Active" if api_token else "Required",
            "kpi_foot": "Unlocked-free runtime injection via Bolt Vault slot",
            "copy_text": f"API Token fingerprint={api_fp} hmac={api_hmac} env={env_name}",
        },
        {
            "id": "slot-signing-secret",
            "title": "Webhook Signing Secret",
            "subtitle": f"BOLT_VAULT_DEMO_SIGNING_SECRET - {'Injected' if signing_secret else 'Not set (optional)'}",
            "kpi_label": "BOLT_VAULT_DEMO_SIGNING_SECRET",
            "kpi_value": f"hmac:{sign_hmac}" if signing_secret else "Optional (unset)",
            "kpi_note": f"SHA-256 {sign_fp} ({len(signing_secret)} chars)" if signing_secret else "Set in Settings to verify custom env override",
            "kpi_badge": "Custom env" if signing_secret else "Optional",
            "kpi_foot": "Uses slot env override BOLT_VAULT_DEMO_SIGNING_SECRET",
            "copy_text": f"Signing secret fingerprint={sign_fp} hmac={sign_hmac}",
        },
        {
            "id": "setting-environment",
            "title": f"Environment: {env_name}",
            "subtitle": "Non-secret app preference (BOLT_SETTING_ENVIRONMENT)",
            "kpi_label": "ACTIVE ENVIRONMENT",
            "kpi_value": env_name.upper(),
            "kpi_note": "Read from BOLT_SETTING_ENVIRONMENT",
            "kpi_badge": "Setting",
            "kpi_foot": "Try View -> Inspect to verify stdout secret redaction",
            "copy_text": f"Environment={env_name}",
        },
    ]


def build_inspect(env_name: str, api_token: str, signing_secret: str) -> list[dict[str, Any]]:
    api_fp, api_hmac = fingerprint_and_hmac(api_token, env_name)
    sign_fp, sign_hmac = fingerprint_and_hmac(signing_secret, env_name)
    rows: list[dict[str, Any]] = [
        {
            "id": "inspect-api-token",
            "title": "BOLT_VAULT_API_TOKEN",
            "subtitle": f"Environment {env_name} - HMAC {api_hmac}",
            "f1": "BOLT_VAULT_API_TOKEN",
            "f2": f"Injected ({len(api_token)} chars)" if api_token else "Unset",
            "f3": api_fp,
            "f4": api_hmac,
            "body": (
                f"Runtime received {len(api_token)}-char secret cleanly.\n"
                f"Safe HMAC-SHA256 proof ({env_name}): {api_hmac}\n"
                f"Stdout redaction check (Bolt should mask raw value below):\n"
                f"LEAK_TEST_RAW={api_token}"
            ),
            "copy_text": f"BOLT_VAULT_API_TOKEN sha256={api_fp} hmac={api_hmac}",
        },
        {
            "id": "inspect-signing-secret",
            "title": "BOLT_VAULT_DEMO_SIGNING_SECRET",
            "subtitle": "Injected" if signing_secret else "Optional slot unset",
            "f1": "BOLT_VAULT_DEMO_SIGNING_SECRET",
            "f2": f"Injected ({len(signing_secret)} chars)" if signing_secret else "Unset",
            "f3": sign_fp,
            "f4": sign_hmac,
            "body": (
                (
                    f"Custom env override active ({len(signing_secret)} chars).\n"
                    f"Safe HMAC-SHA256 proof ({env_name}): {sign_hmac}\n"
                    f"LEAK_TEST_RAW={signing_secret}"
                )
                if signing_secret
                else "No optional BOLT_VAULT_DEMO_SIGNING_SECRET configured in Settings."
            ),
            "copy_text": f"BOLT_VAULT_DEMO_SIGNING_SECRET sha256={sign_fp} hmac={sign_hmac}",
        },
    ]
    return rows


def main(argv: list[str]) -> int:
    view = (argv[1] if len(argv) > 1 else "overview").strip().lower()
    env_name = load_setting("environment", "staging")
    api_token = os.environ.get("BOLT_VAULT_API_TOKEN", "")
    signing_secret = os.environ.get("BOLT_VAULT_DEMO_SIGNING_SECRET", "")

    if view == "inspect":
        out = build_inspect(env_name, api_token, signing_secret)
    else:
        out = build_overview(env_name, api_token, signing_secret)

    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
