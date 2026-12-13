// Built-in sensitivity scanner for gallery apps (!personal).
// Zero-dependency ESM port of Bolt's sensitive-content rules: secrets, non-example email addresses,
// and internal/local URLs. Used by `lint` (gallery mode) so sensitive items are caught offline.

const INTERNAL_SUFFIXES = [
	'.local',
	'.internal',
	'.corp',
	'.lan',
	'.intranet',
	'.home.arpa',
	'.localdomain',
];

const EXAMPLE_EMAIL_RE = /@(?:[a-z0-9-]+\.)*example\.(?:com|org|net)$/i;
const NOREPLY_EMAIL_RE = /^(?:noreply@|.*@users\.noreply\.github\.com$)/i;

const EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;
const URL_RE = /\b(?:https?|wss?):\/\/([^\s/?#"'<>`{}|\\^]+)[^\s"'<>`]*/gi;

const SECRET_RULES = [
	{
		label: 'Private key (PEM)',
		re: /-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED |PGP )?PRIVATE KEY-----/g,
	},
	{
		label: 'JSON Web Token',
		re: /\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b/g,
	},
	{
		label: 'GitHub token',
		re: /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/g,
	},
	{
		label: 'Stripe live key',
		re: /\b(?:sk|rk|pk)_live_[A-Za-z0-9]{16,}\b/g,
	},
	{
		label: 'API secret key',
		// Ignore explicit demo/example/placeholder prefixes (e.g. sk-demo-... in vault-slot-demo).
		re: /\bsk-(?!demo-|example-|placeholder-|your[_-])[A-Za-z0-9_-]{20,}\b/g,
	},
	{
		label: 'AWS access key',
		re: /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/g,
	},
	{
		label: 'Slack token',
		re: /\bxox[baprs]-[A-Za-z0-9-]{10,}\b/g,
	},
	{
		label: 'Google API key',
		re: /\bAIza[0-9A-Za-z_-]{35}\b/g,
	},
];

function stripPort(host) {
	const raw = String(host || '').toLowerCase().replace(/\.+$/, '');
	if (raw.startsWith('[')) {
		const end = raw.indexOf(']');
		return end > 0 ? raw.slice(1, end) : raw.slice(1);
	}
	return raw.replace(/:\d+$/, '');
}

/**
 * True when a host only resolves inside one person's machine or private network:
 * loopback, RFC 1918 / link-local IPv4 ranges, single-word hosts, and reserved internal suffixes.
 */
export function isInternalHost(host) {
	const h = stripPort(host);
	if (!h) return false;
	if (h === 'localhost' || h === '::1') return true;
	const ip = h.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
	if (ip) {
		const octets = [Number(ip[1]), Number(ip[2]), Number(ip[3]), Number(ip[4])];
		if (octets.some((n) => n > 255)) return false;
		const [a, b] = octets;
		return (
			a === 10 ||
			a === 127 ||
			(a === 172 && b >= 16 && b <= 31) ||
			(a === 192 && b === 168) ||
			(a === 169 && b === 254)
		);
	}
	if (/^(?:fe80:|f[cd][0-9a-f]{2}:)/i.test(h)) return true;
	if (!h.includes('.')) return true;
	return INTERNAL_SUFFIXES.some((s) => h.endsWith(s));
}

function overlaps(out, start, end) {
	return out.some((f) => f.start < end && start < f.end);
}

/**
 * Find all sensitive spans in `text`, ordered by offset, non-overlapping.
 * Each finding carries { code, kind, label, start, end, value }.
 */
export function findSensitive(text) {
	if (!text) return [];
	const out = [];

	for (const { label, re } of SECRET_RULES) {
		const g = new RegExp(re.source, re.flags);
		for (const m of text.matchAll(g)) {
			const start = m.index ?? 0;
			const end = start + m[0].length;
			if (overlaps(out, start, end)) continue;
			out.push({
				code: 'sensitive_secret',
				kind: 'secret',
				label,
				start,
				end,
				value: m[0],
			});
		}
	}

	for (const m of text.matchAll(new RegExp(URL_RE.source, URL_RE.flags))) {
		const hostPart = m[1].split('@').pop() ?? '';
		if (!isInternalHost(hostPart)) continue;
		const start = m.index ?? 0;
		const end = start + m[0].length;
		if (overlaps(out, start, end)) continue;
		out.push({
			code: 'sensitive_internal_url',
			kind: 'internal_url',
			label: 'Internal link',
			start,
			end,
			value: m[0],
		});
	}

	for (const m of text.matchAll(new RegExp(EMAIL_RE.source, EMAIL_RE.flags))) {
		const email = m[0];
		if (EXAMPLE_EMAIL_RE.test(email) || NOREPLY_EMAIL_RE.test(email)) continue;
		const start = m.index ?? 0;
		const end = start + email.length;
		// Skip userinfo inside a URL (scheme://user:pass@host).
		if (/:\/\/[^\s@/]*$/.test(text.slice(Math.max(0, start - 64), start))) continue;
		if (overlaps(out, start, end)) continue;
		out.push({
			code: 'sensitive_email',
			kind: 'email',
			label: 'Email address',
			start,
			end,
			value: email,
		});
	}

	return out.sort((a, b) => a.start - b.start);
}

/**
 * Scan one gallery file and return deduplicated error findings ready for lintApp.
 * Raw secret values are never echoed in messages.
 */
export function scanSensitive(text, relPath) {
	const findings = [];
	const seen = new Set();
	for (const f of findSensitive(text)) {
		const key = `${f.code}:${f.code === 'sensitive_secret' ? f.label : f.value.toLowerCase()}`;
		if (seen.has(key)) continue;
		seen.add(key);
		const line = text.slice(0, f.start).split('\n').length;
		let message;
		if (f.code === 'sensitive_secret') {
			message = `${relPath} contains something shaped like a ${f.label}; remove secrets from the app before sharing (use Bolt Vault or environment variables instead)`;
		} else if (f.code === 'sensitive_email') {
			message = `${relPath} contains an email address (${f.value}); replace it with an @example.com placeholder`;
		} else {
			message = `${relPath} contains an internal or local URL (${f.value}); replace it with a public URL or remove it`;
		}
		findings.push({ level: 'error', code: f.code, message, path: relPath, line });
	}
	return findings;
}
