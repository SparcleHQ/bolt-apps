#!/usr/bin/env node
// Demo OpenAI-compatible SSE server for hermes-live.
import http from 'node:http';
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { stripCollaboratorPreamble } from './lib/prompt.mjs';

const DEFAULT_HOST = '127.0.0.1';
const DEFAULT_PORT = 18642;
const MODEL_ID = 'hermes-3-demo';

function sendJson(res, statusCode, body, extraHeaders = {}) {
	const payload = JSON.stringify(body);
	res.writeHead(statusCode, {
		'Content-Type': 'application/json; charset=utf-8',
		'Content-Length': Buffer.byteLength(payload),
		'Cache-Control': 'no-store',
		...extraHeaders,
	});
	res.end(payload);
}

function readJsonBody(req) {
	return new Promise((resolve, reject) => {
		const chunks = [];
		let total = 0;
		req.on('data', (chunk) => {
			total += chunk.length;
			if (total > 1024 * 1024) {
				reject(new Error('Request body too large'));
				req.destroy();
				return;
			}
			chunks.push(chunk);
		});
		req.on('end', () => {
			const raw = Buffer.concat(chunks).toString('utf8').trim();
			if (!raw) return resolve({});
			try {
				resolve(JSON.parse(raw));
			} catch (err) {
				reject(err);
			}
		});
		req.on('error', reject);
	});
}

function lastUserPrompt(messages) {
	if (!Array.isArray(messages)) return '';
	for (let i = messages.length - 1; i >= 0; i--) {
		const msg = messages[i];
		if (msg && msg.role === 'user' && typeof msg.content === 'string') {
			return stripCollaboratorPreamble(msg.content);
		}
	}
	return '';
}

function buildReplyChunks(prompt) {
	const widget = {
		kind: 'chart',
		bind: {
			type: 'bar',
			x: 'service',
			y: 'latency_ms',
			label: 'Service Latency (ms)',
			unit: 'ms',
			limit: 50,
			limit_label: 'SLO',
		},
		rows: [
			{ service: 'api-gw', latency_ms: 24, rps: 440 },
			{ service: 'auth-svc', latency_ms: 15, rps: 225 },
			{ service: 'search-idx', latency_ms: 54, rps: 130 },
			{ service: 'worker-q', latency_ms: 31, rps: 190 },
		],
	};

	const intro = prompt
		? `Telemetry summary for "${prompt.slice(0, 80)}":\n\n`
		: 'Here is the current telemetry summary:\n\n';

	return [
		intro,
		'Most services are within target latency, with ',
		'`search-idx` exceeding the 50 ms SLO.\n\n',
		'```bolt-widget\n',
		JSON.stringify(widget),
		'\n```\n\n',
		'Checked 4 services across the local cluster.',
	];
}

function delay(ms) {
	return new Promise((resolve) => setTimeout(resolve, ms));
}

/** Start the hermes-sse OpenAI-compatible HTTP + SSE server. */
export async function startServer({
	host = DEFAULT_HOST,
	port = DEFAULT_PORT,
	chunkDelayMs = 15,
} = {}) {
	const server = http.createServer(async (req, res) => {
		const pathname = new URL(req.url || '/', `http://${req.headers.host || host}`).pathname;

		if (req.method === 'GET' && pathname === '/health') {
			return sendJson(res, 200, { ok: true, server: 'hermes-sse' });
		}

		if (req.method === 'GET' && pathname === '/v1/models') {
			return sendJson(res, 200, {
				object: 'list',
				data: [{ id: MODEL_ID, object: 'model' }],
			});
		}

		if (req.method === 'POST' && pathname === '/v1/chat/completions') {
			let body;
			try {
				body = await readJsonBody(req);
			} catch {
				return sendJson(res, 400, { error: { message: 'Invalid JSON request body' } });
			}

			const sessionId = typeof req.headers['x-hermes-session-id'] === 'string'
				? req.headers['x-hermes-session-id'].trim()
				: '';
			const extraHeaders = sessionId ? { 'x-hermes-session-id': sessionId } : {};
			const model = typeof body.model === 'string' && body.model.trim() ? body.model.trim() : MODEL_ID;
			const prompt = lastUserPrompt(body.messages);
			const chunks = buildReplyChunks(prompt);
			const completionId = `chatcmpl-${crypto.randomUUID().slice(0, 8)}`;
			const created = Math.floor(Date.now() / 1000);

			if (body.stream === false) {
				return sendJson(res, 200, {
					id: completionId,
					object: 'chat.completion',
					created,
					model,
					choices: [{
						index: 0,
						message: { role: 'assistant', content: chunks.join('') },
						finish_reason: 'stop',
					}],
				}, extraHeaders);
			}

			res.writeHead(200, {
				'Content-Type': 'text/event-stream; charset=utf-8',
				'Cache-Control': 'no-cache, no-transform',
				'Connection': 'keep-alive',
				...extraHeaders,
			});

			let aborted = false;
			res.on('close', () => { aborted = true; });

			for (let i = 0; i < chunks.length; i++) {
				if (aborted || res.destroyed) return;
				const delta = i === 0 ? { role: 'assistant', content: chunks[i] } : { content: chunks[i] };
				const event = {
					id: completionId,
					object: 'chat.completion.chunk',
					created,
					model,
					choices: [{ index: 0, delta, finish_reason: null }],
				};
				res.write(`data: ${JSON.stringify(event)}\n\n`);
				if (chunkDelayMs > 0) await delay(chunkDelayMs);
			}

			if (aborted || res.destroyed) return;
			const stopEvent = {
				id: completionId,
				object: 'chat.completion.chunk',
				created,
				model,
				choices: [{ index: 0, delta: {}, finish_reason: 'stop' }],
			};
			res.write(`data: ${JSON.stringify(stopEvent)}\n\n`);
			res.write('data: [DONE]\n\n');
			res.end();
			return;
		}

		return sendJson(res, 404, { error: 'Not found' });
	});

	await new Promise((resolve, reject) => {
		server.once('error', reject);
		server.listen(port, host, () => {
			server.off('error', reject);
			resolve();
		});
	});

	const addr = server.address();
	const actualHost = addr && typeof addr === 'object' ? addr.address : host;
	const actualPort = addr && typeof addr === 'object' ? addr.port : port;
	const url = `http://${actualHost}:${actualPort}`;

	async function close() {
		if (typeof server.closeAllConnections === 'function') {
			server.closeAllConnections();
		}
		await new Promise((resolve) => server.close(() => resolve()));
	}

	return { url, port: actualPort, close };
}

function parseCliArgs(argv) {
	let port = process.env.PORT !== undefined ? Number(process.env.PORT) : DEFAULT_PORT;
	let host = process.env.HOST || DEFAULT_HOST;
	for (let i = 0; i < argv.length; i++) {
		if (argv[i] === '--port' && argv[i + 1]) port = Number(argv[++i]);
		else if (argv[i] === '--host' && argv[i + 1]) host = argv[++i];
	}
	return { host, port };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
	const opts = parseCliArgs(process.argv.slice(2));
	const srv = await startServer(opts);
	console.log(`[hermes-sse] listening on ${srv.url} (POST ${srv.url}/v1/chat/completions)`);
	const shutdown = async () => {
		await srv.close();
		process.exit(0);
	};
	process.once('SIGINT', shutdown);
	process.once('SIGTERM', shutdown);
}
