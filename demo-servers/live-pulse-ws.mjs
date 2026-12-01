#!/usr/bin/env node
// Demo HTTP + WebSocket telemetry server for live-pulse-ws and live-metrics-http.
import http from 'node:http';
import { pathToFileURL } from 'node:url';
import { createWebSocketServer } from './lib/ws.mjs';

const DEFAULT_HOST = '127.0.0.1';
const DEFAULT_PORT = 18644;
const DEFAULT_INTERVAL_MS = 1500;
const SLO_LATENCY_MS = 50;

const SERVICE_PROFILES = [
	{ id: 'api', name: 'api-gw', baseLat: 26, latAmp: 28, phase: 0.0, baseRps: 420, rpsAmp: 85, baseQueue: 2 },
	{ id: 'auth', name: 'auth-svc', baseLat: 16, latAmp: 12, phase: 1.3, baseRps: 215, rpsAmp: 40, baseQueue: 1 },
	{ id: 'search', name: 'search-idx', baseLat: 36, latAmp: 24, phase: 2.4, baseRps: 145, rpsAmp: 35, baseQueue: 6 },
	{ id: 'worker', name: 'worker-q', baseLat: 22, latAmp: 20, phase: 3.7, baseRps: 190, rpsAmp: 50, baseQueue: 4 },
];

/** Build a snapshot of service telemetry rows for the given tick. */
export function buildServices(tick) {
	return SERVICE_PROFILES.map((svc, idx) => {
		const wave = Math.sin(tick * 0.75 + svc.phase);
		const latency_ms = Math.max(5, Math.round(svc.baseLat + svc.latAmp * wave));
		const rps = Math.max(10, Math.round(svc.baseRps + svc.rpsAmp * Math.cos(tick * 0.55 + idx)));
		const queue_depth = Math.max(0, Math.round(svc.baseQueue + (latency_ms > SLO_LATENCY_MS ? 9 : 3 * (wave + 1))));
		const status = latency_ms > SLO_LATENCY_MS ? 'degraded' : 'ok';
		return {
			id: svc.id,
			name: svc.name,
			status,
			latency_ms,
			rps,
			queue_depth,
			tick,
		};
	});
}

function sendJson(res, statusCode, body) {
	const payload = JSON.stringify(body);
	res.writeHead(statusCode, {
		'Content-Type': 'application/json; charset=utf-8',
		'Content-Length': Buffer.byteLength(payload),
		'Cache-Control': 'no-store',
	});
	res.end(payload);
}

/** Start the live-pulse-ws HTTP + WebSocket server. */
export async function startServer({
	host = DEFAULT_HOST,
	port = DEFAULT_PORT,
	intervalMs = DEFAULT_INTERVAL_MS,
} = {}) {
	let tick = 1;
	const timers = new Set();

	const wss = createWebSocketServer({
		onConnection(ws) {
			ws.sendJson(buildServices(tick));
			const timer = setInterval(() => {
				tick += 1;
				ws.sendJson(buildServices(tick));
			}, intervalMs);
			timers.add(timer);
			ws.on('close', () => {
				clearInterval(timer);
				timers.delete(timer);
			});
		},
	});

	const server = http.createServer((req, res) => {
		const pathname = new URL(req.url || '/', `http://${req.headers.host || host}`).pathname;
		if (req.method === 'GET' && pathname === '/health') {
			return sendJson(res, 200, { ok: true, server: 'live-pulse-ws' });
		}
		if (req.method === 'GET' && pathname === '/api/metrics') {
			const services = buildServices(tick);
			tick += 1;
			return sendJson(res, 200, { services });
		}
		return sendJson(res, 404, { error: 'Not found' });
	});

	server.on('upgrade', (req, socket, head) => {
		const pathname = new URL(req.url || '/', `http://${req.headers.host || host}`).pathname;
		if (pathname !== '/ws') {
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
	const wsUrl = `ws://${actualHost}:${actualPort}/ws`;

	async function close() {
		for (const timer of timers) clearInterval(timer);
		timers.clear();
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
	let intervalMs = DEFAULT_INTERVAL_MS;
	for (let i = 0; i < argv.length; i++) {
		if (argv[i] === '--port' && argv[i + 1]) port = Number(argv[++i]);
		else if (argv[i] === '--host' && argv[i + 1]) host = argv[++i];
		else if (argv[i] === '--interval' && argv[i + 1]) intervalMs = Number(argv[++i]);
	}
	return { host, port, intervalMs };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
	const opts = parseCliArgs(process.argv.slice(2));
	const srv = await startServer(opts);
	console.log(`[live-pulse-ws] listening on ${srv.url} (WS: ${srv.wsUrl}, HTTP: ${srv.url}/api/metrics)`);
	const shutdown = async () => {
		await srv.close();
		process.exit(0);
	};
	process.once('SIGINT', shutdown);
	process.once('SIGTERM', shutdown);
}
