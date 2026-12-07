#!/usr/bin/env node
// Demo ACP-over-WebSocket JSON-RPC 2.0 server for acp-agent-live.
import http from 'node:http';
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { createWebSocketServer } from './lib/ws.mjs';
import { stripCollaboratorPreamble } from './lib/prompt.mjs';

const DEFAULT_HOST = '127.0.0.1';
const DEFAULT_PORT = 18643;
const DEFAULT_PATH = '/acp';

function sendJson(res, statusCode, body) {
	const payload = JSON.stringify(body);
	res.writeHead(statusCode, {
		'Content-Type': 'application/json; charset=utf-8',
		'Content-Length': Buffer.byteLength(payload),
		'Cache-Control': 'no-store',
	});
	res.end(payload);
}

function extractPromptText(prompt) {
	if (typeof prompt === 'string') return stripCollaboratorPreamble(prompt);
	if (Array.isArray(prompt)) {
		const joined = prompt
			.filter((part) => part && part.type === 'text' && typeof part.text === 'string')
			.map((part) => part.text)
			.join(' ');
		return stripCollaboratorPreamble(joined);
	}
	return '';
}

function buildAgentChunks(promptText) {
	const tableWidget = {
		kind: 'table',
		bind: {
			columns: [
				{ field: 'service', label: 'Service' },
				{ field: 'latency_ms', label: 'p95', unit: 'ms', bars: true, align: 'right', total: 'avg' },
				{ field: 'rps', label: 'Req/s', align: 'right', total: 'sum' },
				{ field: 'status', label: 'Status' },
			],
		},
		rows: [
			{ service: 'api-gw', latency_ms: 22, rps: 430, status: 'ok' },
			{ service: 'auth-svc', latency_ms: 14, rps: 218, status: 'ok' },
			{ service: 'search-idx', latency_ms: 52, rps: 128, status: 'degraded' },
			{ service: 'worker-q', latency_ms: 29, rps: 185, status: 'ok' },
		],
	};

	const intro = promptText
		? `ACP agent check for "${promptText.slice(0, 80)}":\n\n`
		: 'ACP agent cluster status:\n\n';

	return [
		intro,
		'Collected p95 latency and throughput across 4 local services.\n\n',
		'```bolt-widget\n',
		JSON.stringify(tableWidget),
		'\n```\n\n',
		'One service (`search-idx`) is above the 50 ms target.',
	];
}

function delay(ms) {
	return new Promise((resolve) => setTimeout(resolve, ms));
}

/** Start the acp-agent HTTP + WebSocket JSON-RPC server. */
export async function startServer({
	host = DEFAULT_HOST,
	port = DEFAULT_PORT,
	path = DEFAULT_PATH,
	chunkDelayMs = 15,
} = {}) {
	const sessions = new Set();

	const wss = createWebSocketServer({
		onConnection(ws) {
			ws.on('message', async (raw) => {
				if (typeof raw !== 'string') return;
				let msg;
				try {
					msg = JSON.parse(raw);
				} catch {
					ws.sendJson({
						jsonrpc: '2.0',
						id: null,
						error: { code: -32700, message: 'Parse error' },
					});
					return;
				}

				if (!msg || msg.jsonrpc !== '2.0' || typeof msg.method !== 'string') {
					if (msg && msg.id !== undefined) {
						ws.sendJson({
							jsonrpc: '2.0',
							id: msg.id,
							error: { code: -32600, message: 'Invalid Request' },
						});
					}
					return;
				}

				const { id, method, params = {} } = msg;

				if (method === 'initialize') {
					ws.sendJson({
						jsonrpc: '2.0',
						id,
						result: {
							protocolVersion: 1,
							agentCapabilities: { loadSession: false },
							agentInfo: {
								name: 'bolt-acp-demo',
								title: 'Bolt ACP Demo Agent',
								version: '0.1.0',
							},
						},
					});
					return;
				}

				if (method === 'session/new') {
					const sessionId = `acp-${crypto.randomUUID().slice(0, 8)}`;
					sessions.add(sessionId);
					ws.sendJson({
						jsonrpc: '2.0',
						id,
						result: { sessionId },
					});
					return;
				}

				if (method === 'session/prompt') {
					const sessionId = typeof params.sessionId === 'string' && params.sessionId
						? params.sessionId
						: 'acp-default';
					const promptText = extractPromptText(params.prompt);
					const chunks = buildAgentChunks(promptText);

					for (const chunk of chunks) {
						if (ws.closed) return;
						ws.sendJson({
							jsonrpc: '2.0',
							method: 'session/update',
							params: {
								sessionId,
								update: {
									sessionUpdate: 'agent_message_chunk',
									content: { type: 'text', text: chunk },
								},
							},
						});
						if (chunkDelayMs > 0) await delay(chunkDelayMs);
					}

					if (ws.closed) return;
					ws.sendJson({
						jsonrpc: '2.0',
						id,
						result: { stopReason: 'end_turn' },
					});
					return;
				}

				if (id !== undefined) {
					ws.sendJson({
						jsonrpc: '2.0',
						id,
						error: { code: -32601, message: `Method not found: ${method}` },
					});
				}
			});
		},
	});

	const server = http.createServer((req, res) => {
		const pathname = new URL(req.url || '/', `http://${req.headers.host || host}`).pathname;
		if (req.method === 'GET' && pathname === '/health') {
			return sendJson(res, 200, { ok: true, server: 'acp-agent' });
		}
		return sendJson(res, 404, { error: 'Not found' });
	});

	server.on('upgrade', (req, socket, head) => {
		const pathname = new URL(req.url || '/', `http://${req.headers.host || host}`).pathname;
		if (pathname !== path) {
			socket.write('HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n');
			socket.destroy();
			return;
		}
		wss.handleUpgrade(req, socket, head);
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
	const wsUrl = `ws://${actualHost}:${actualPort}${path}`;

	async function close() {
		wss.closeAll(1001, 'Server shutting down');
		if (typeof server.closeAllConnections === 'function') {
			server.closeAllConnections();
		}
		await new Promise((resolve) => server.close(() => resolve()));
	}

	return { url, wsUrl, port: actualPort, close };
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
	console.log(`[acp-agent] listening on ${srv.url} (ACP WS: ${srv.wsUrl})`);
	const shutdown = async () => {
		await srv.close();
		process.exit(0);
	};
	process.once('SIGINT', shutdown);
	process.once('SIGTERM', shutdown);
}
