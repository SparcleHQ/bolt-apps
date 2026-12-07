// Run: node --test toolkit/test/demo-servers.test.mjs
// Self-contained integration tests for demo-servers/* (HTTP, SSE, RFC 6455 WebSocket, and ACP JSON-RPC).
import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import http from 'node:http';
import net from 'node:net';
import { startServer as startLivePulseWs, buildServices } from '../../demo-servers/live-pulse-ws.mjs';
import { startServer as startHermesSse } from '../../demo-servers/hermes-sse.mjs';
import { startServer as startAcpAgent } from '../../demo-servers/acp-agent.mjs';
import { startAll } from '../../demo-servers/start-all.mjs';

function httpRequest(url, { method = 'GET', headers = {}, body = null } = {}) {
	return new Promise((resolve, reject) => {
		const u = new URL(url);
		const req = http.request({
			hostname: u.hostname,
			port: u.port,
			path: `${u.pathname}${u.search}`,
			method,
			headers,
		}, (res) => {
			const chunks = [];
			res.on('data', (c) => chunks.push(c));
			res.on('end', () => {
				resolve({
					status: res.statusCode,
					headers: res.headers,
					body: Buffer.concat(chunks).toString('utf8'),
				});
			});
		});
		req.on('error', reject);
		if (body !== null) req.write(body);
		req.end();
	});
}

function encodeClientFrame(opcode, payload) {
	const data = Buffer.isBuffer(payload) ? payload : Buffer.from(String(payload), 'utf8');
	const len = data.length;
	const mask = crypto.randomBytes(4);
	let header;
	if (len < 126) {
		header = Buffer.allocUnsafe(2);
		header[0] = 0x80 | (opcode & 0x0f);
		header[1] = 0x80 | len;
	} else if (len < 65536) {
		header = Buffer.allocUnsafe(4);
		header[0] = 0x80 | (opcode & 0x0f);
		header[1] = 0x80 | 126;
		header.writeUInt16BE(len, 2);
	} else {
		header = Buffer.allocUnsafe(10);
		header[0] = 0x80 | (opcode & 0x0f);
		header[1] = 0x80 | 127;
		header.writeBigUInt64BE(BigInt(len), 2);
	}
	const masked = Buffer.allocUnsafe(len);
	for (let i = 0; i < len; i++) masked[i] = data[i] ^ mask[i & 3];
	return Buffer.concat([header, mask, masked]);
}

function tryReadServerFrame(buf) {
	if (buf.length < 2) return null;
	const opcode = buf[0] & 0x0f;
	const masked = (buf[1] & 0x80) !== 0;
	assert.equal(masked, false, 'server WebSocket frames must not be masked');
	let len = buf[1] & 0x7f;
	let offset = 2;
	if (len === 126) {
		if (buf.length < 4) return null;
		len = buf.readUInt16BE(2);
		offset = 4;
	} else if (len === 127) {
		if (buf.length < 10) return null;
		len = Number(buf.readBigUInt64BE(2));
		offset = 10;
	}
	if (buf.length < offset + len) return null;
	const payload = Buffer.from(buf.subarray(offset, offset + len));
	return { opcode, payload, bytesConsumed: offset + len };
}

function connectWs(wsUrl) {
	const u = new URL(wsUrl);
	const key = crypto.randomBytes(16).toString('base64');
	const expectedAccept = crypto
		.createHash('sha1')
		.update(`${key}258EAFA5-E914-47DA-95CA-C5AB0DC85B11`)
		.digest('base64');

	return new Promise((resolve, reject) => {
		const socket = net.createConnection({ host: u.hostname, port: Number(u.port) });
		let rawBuf = Buffer.alloc(0);
		let upgraded = false;
		const queue = [];
		const waiters = [];

		function pushFrame(frame) {
			if (waiters.length > 0) {
				waiters.shift()(frame);
			} else {
				queue.push(frame);
			}
		}

		socket.on('error', (err) => {
			if (!upgraded) reject(err);
		});

		socket.on('connect', () => {
			const req = [
				`GET ${u.pathname}${u.search} HTTP/1.1`,
				`Host: ${u.host}`,
				'Upgrade: websocket',
				'Connection: Upgrade',
				`Sec-WebSocket-Key: ${key}`,
				'Sec-WebSocket-Version: 13',
				'',
				'',
			].join('\r\n');
			socket.write(req);
		});

		socket.on('data', (chunk) => {
			rawBuf = rawBuf.length === 0 ? chunk : Buffer.concat([rawBuf, chunk]);
			if (!upgraded) {
				const sep = rawBuf.indexOf('\r\n\r\n');
				if (sep === -1) return;
				const headerText = rawBuf.subarray(0, sep).toString('utf8');
				rawBuf = rawBuf.subarray(sep + 4);
				assert.match(headerText, /^HTTP\/1\.1 101 Switching Protocols/i);
				assert.ok(headerText.includes(`Sec-WebSocket-Accept: ${expectedAccept}`));
				upgraded = true;
				resolve(client);
			}

			while (rawBuf.length > 0) {
				const frame = tryReadServerFrame(rawBuf);
				if (!frame) break;
				rawBuf = rawBuf.subarray(frame.bytesConsumed);
				pushFrame(frame);
			}
		});

		const client = {
			sendText(text) {
				socket.write(encodeClientFrame(0x1, text));
			},
			sendJson(obj) {
				socket.write(encodeClientFrame(0x1, JSON.stringify(obj)));
			},
			sendPing(payload) {
				socket.write(encodeClientFrame(0x9, payload));
			},
			nextFrame(timeoutMs = 3000) {
				if (queue.length > 0) return Promise.resolve(queue.shift());
				return new Promise((res, rej) => {
					const timer = setTimeout(() => rej(new Error('Timed out waiting for WebSocket frame')), timeoutMs);
					waiters.push((frame) => {
						clearTimeout(timer);
						res(frame);
					});
				});
			},
			async nextJson(timeoutMs = 3000) {
				while (true) {
					const f = await client.nextFrame(timeoutMs);
					if (f.opcode === 0x1) return JSON.parse(f.payload.toString('utf8'));
				}
			},
			close() {
				if (!socket.destroyed) {
					const closePayload = Buffer.allocUnsafe(2);
					closePayload.writeUInt16BE(1000, 0);
					socket.write(encodeClientFrame(0x8, closePayload));
					socket.end();
				}
			},
		};
	});
}

function extractBoltWidget(markdownText) {
	const m = markdownText.match(/```bolt-widget\n([\s\S]*?)\n```/);
	assert.ok(m, 'reply contains a ```bolt-widget fenced JSON block');
	return JSON.parse(m[1]);
}

test('GET /health responds 200 on all three demo servers', async () => {
	const [pulse, hermes, acp] = await Promise.all([
		startLivePulseWs({ port: 0, intervalMs: 500 }),
		startHermesSse({ port: 0, chunkDelayMs: 1 }),
		startAcpAgent({ port: 0, chunkDelayMs: 1 }),
	]);
	try {
		const r1 = await httpRequest(`${pulse.url}/health`);
		assert.equal(r1.status, 200);
		assert.deepEqual(JSON.parse(r1.body), { ok: true, server: 'live-pulse-ws' });

		const r2 = await httpRequest(`${hermes.url}/health`);
		assert.equal(r2.status, 200);
		assert.deepEqual(JSON.parse(r2.body), { ok: true, server: 'hermes-sse' });

		const r3 = await httpRequest(`${acp.url}/health`);
		assert.equal(r3.status, 200);
		assert.deepEqual(JSON.parse(r3.body), { ok: true, server: 'acp-agent' });
	} finally {
		await Promise.all([pulse.close(), hermes.close(), acp.close()]);
	}
});

test('live-pulse-ws serves GET /api/metrics matching live-metrics-http schema and crosses 50ms SLO', async () => {
	const pulse = await startLivePulseWs({ port: 0, intervalMs: 500 });
	try {
		const res = await httpRequest(`${pulse.url}/api/metrics`);
		assert.equal(res.status, 200);
		const body = JSON.parse(res.body);
		assert.ok(Array.isArray(body.services) && body.services.length >= 2);
		for (const row of body.services) {
			for (const key of ['id', 'name', 'status', 'latency_ms', 'rps', 'queue_depth', 'tick']) {
				assert.ok(key in row, `row has field ${key}`);
			}
			assert.equal(typeof row.latency_ms, 'number');
			assert.equal(typeof row.rps, 'number');
			assert.equal(typeof row.queue_depth, 'number');
			assert.equal(typeof row.tick, 'number');
		}
		// Verify telemetry ticks cross the 50ms SLO threshold so charts animate cleanly.
		const samples = Array.from({ length: 12 }, (_, i) => buildServices(i + 1)).flat();
		assert.ok(samples.some((s) => s.latency_ms > 50), 'some samples cross 50ms SLO');
		assert.ok(samples.some((s) => s.latency_ms <= 50), 'some samples are within 50ms SLO');
	} finally {
		await pulse.close();
	}
});

test('live-pulse-ws upgrades WS /ws, handles ping/pong, and streams JSON array ticks', async () => {
	const pulse = await startLivePulseWs({ port: 0, intervalMs: 50 });
	let ws;
	try {
		ws = await connectWs(pulse.wsUrl);
		const first = await ws.nextJson();
		assert.ok(Array.isArray(first) && first.length >= 2);
		const firstTick = first[0].tick;

		ws.sendPing('bolt-ping');
		let pongFrame;
		let second;
		for (let i = 0; i < 6 && (!pongFrame || !second); i++) {
			const frame = await ws.nextFrame();
			if (frame.opcode === 0xA) {
				pongFrame = frame;
			} else if (frame.opcode === 0x1) {
				const parsed = JSON.parse(frame.payload.toString('utf8'));
				if (Array.isArray(parsed) && parsed[0].tick > firstTick) second = parsed;
			}
		}
		assert.ok(pongFrame, 'received pong frame');
		assert.equal(pongFrame.payload.toString('utf8'), 'bolt-ping');
		assert.ok(second, 'received pushed update with higher tick');
		assert.ok(second[0].tick > firstTick);
	} finally {
		if (ws) ws.close();
		await pulse.close();
	}
});

test('hermes-sse serves /v1/models and streams OpenAI SSE with echoed session header and bolt-widget', async () => {
	const hermes = await startHermesSse({ port: 0, chunkDelayMs: 1 });
	try {
		const modelsRes = await httpRequest(`${hermes.url}/v1/models`);
		assert.equal(modelsRes.status, 200);
		const models = JSON.parse(modelsRes.body);
		assert.equal(models.object, 'list');
		assert.equal(models.data[0].id, 'hermes-3-demo');

		const sseRes = await httpRequest(`${hermes.url}/v1/chat/completions`, {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
				'x-hermes-session-id': 'sess-42',
			},
			body: JSON.stringify({
				model: 'hermes-3-demo',
				stream: true,
				messages: [{ role: 'user', content: 'Check cluster latency' }],
			}),
		});
		assert.equal(sseRes.status, 200);
		assert.match(String(sseRes.headers['content-type']), /^text\/event-stream/);
		assert.equal(sseRes.headers['x-hermes-session-id'], 'sess-42');
		assert.ok(sseRes.body.endsWith('data: [DONE]\n\n'));

		const events = sseRes.body
			.split('\n\n')
			.map((part) => part.trim())
			.filter(Boolean)
			.map((line) => line.replace(/^data:\s*/, ''));
		assert.equal(events[events.length - 1], '[DONE]');

		let content = '';
		for (const raw of events.slice(0, -1)) {
			const chunk = JSON.parse(raw);
			assert.equal(chunk.object, 'chat.completion.chunk');
			const delta = chunk.choices?.[0]?.delta?.content;
			if (typeof delta === 'string') content += delta;
		}
		assert.match(content, /Check cluster latency/);
		const widget = extractBoltWidget(content);
		assert.equal(widget.kind, 'chart');
		assert.equal(widget.bind.type, 'bar');
		assert.ok(Array.isArray(widget.rows) && widget.rows.length >= 2);

		const preamble = 'You are acting as a collaborator inside Bolt, the user\'s launcher app. Here is their message:\n\nhi';
		const strippedRes = await httpRequest(`${hermes.url}/v1/chat/completions`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({
				model: 'hermes-3-demo',
				stream: false,
				messages: [{ role: 'user', content: preamble }],
			}),
		});
		assert.equal(strippedRes.status, 200);
		const strippedMsg = JSON.parse(strippedRes.body).choices[0].message.content;
		assert.match(strippedMsg, /Telemetry summary for "hi":/);
		assert.doesNotMatch(strippedMsg, /collaborator inside Bolt/);
	} finally {
		await hermes.close();
	}
});

test('acp-agent handles initialize, session/new, and session/prompt streaming on WS /acp', async () => {
	const acp = await startAcpAgent({ port: 0, chunkDelayMs: 1 });
	let ws;
	try {
		ws = await connectWs(acp.wsUrl);

		ws.sendJson({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: 1 } });
		const initRes = await ws.nextJson();
		assert.equal(initRes.id, 1);
		assert.equal(initRes.result.protocolVersion, 1);
		assert.equal(initRes.result.agentInfo.name, 'bolt-acp-demo');

		// Send a >126 byte JSON-RPC request to exercise 126-length masked frame decoding too.
		const longMeta = 'x'.repeat(160);
		ws.sendJson({ jsonrpc: '2.0', id: 2, method: 'session/new', params: { note: longMeta } });
		const sessRes = await ws.nextJson();
		assert.equal(sessRes.id, 2);
		assert.equal(typeof sessRes.result.sessionId, 'string');
		const sessionId = sessRes.result.sessionId;

		ws.sendJson({
			jsonrpc: '2.0',
			id: 3,
			method: 'session/prompt',
			params: {
				sessionId,
				prompt: [{ type: 'text', text: 'Inspect service p95 table' }],
			},
		});

		let assembled = '';
		let promptDone = null;
		let updates = 0;
		while (!promptDone) {
			const msg = await ws.nextJson();
			if (msg.method === 'session/update') {
				updates += 1;
				assert.equal(msg.params.sessionId, sessionId);
				assert.equal(msg.params.update.sessionUpdate, 'agent_message_chunk');
				assert.equal(msg.params.update.content.type, 'text');
				assembled += msg.params.update.content.text;
			} else if (msg.id === 3) {
				promptDone = msg;
			}
		}

		assert.ok(updates >= 3, 'streamed multiple session/update notifications');
		assert.deepEqual(promptDone, { jsonrpc: '2.0', id: 3, result: { stopReason: 'end_turn' } });
		assert.match(assembled, /Inspect service p95 table/);
		const widget = extractBoltWidget(assembled);
		assert.equal(widget.kind, 'table');
		assert.ok(Array.isArray(widget.bind.columns) && widget.bind.columns.length >= 2);
		assert.ok(Array.isArray(widget.rows) && widget.rows.length >= 2);

		ws.sendJson({
			jsonrpc: '2.0',
			id: 4,
			method: 'session/prompt',
			params: {
				sessionId,
				prompt: [{ type: 'text', text: 'You are acting as a collaborator inside Bolt. Here is their message:\n\nHello' }],
			},
		});
		let stripped = '';
		while (true) {
			const msg = await ws.nextJson();
			if (msg.method === 'session/update') stripped += msg.params.update.content.text;
			else if (msg.id === 4) break;
		}
		assert.match(stripped, /ACP agent check for "Hello":/);
		assert.doesNotMatch(stripped, /collaborator inside Bolt/);
	} finally {
		if (ws) ws.close();
		await acp.close();
	}
});

test('startAll starts and closes all three demo servers cleanly', async () => {
	const all = await startAll({ wsPort: 0, hermesPort: 0, acpPort: 0, intervalMs: 200 });
	try {
		const [r1, r2, r3] = await Promise.all([
			httpRequest(`${all.livePulse.url}/health`),
			httpRequest(`${all.hermes.url}/health`),
			httpRequest(`${all.acp.url}/health`),
		]);
		assert.equal(r1.status, 200);
		assert.equal(r2.status, 200);
		assert.equal(r3.status, 200);
	} finally {
		await all.close();
	}
});

function rawUpgradeAttempt(wsUrl, extraHeaders = []) {
	const u = new URL(wsUrl);
	const key = crypto.randomBytes(16).toString('base64');
	return new Promise((resolve, reject) => {
		const socket = net.createConnection({ host: u.hostname, port: Number(u.port) });
		let buf = '';
		let settled = false;
		const finish = (val) => {
			if (settled) return;
			settled = true;
			socket.destroy();
			resolve(val);
		};
		socket.on('error', (err) => { if (!settled) reject(err); });
		socket.on('connect', () => {
			socket.write([
				`GET ${u.pathname}${u.search} HTTP/1.1`,
				`Host: ${u.host}`,
				'Upgrade: websocket',
				'Connection: Upgrade',
				`Sec-WebSocket-Key: ${key}`,
				'Sec-WebSocket-Version: 13',
				...extraHeaders,
				'',
				'',
			].join('\r\n'));
		});
		socket.on('data', (chunk) => {
			buf += chunk.toString('utf8');
			if (buf.includes('\r\n\r\n')) {
				finish(buf.split('\r\n')[0]);
			}
		});
		socket.on('close', () => finish(buf.split('\r\n')[0] || ''));
	});
}

function encodeClientFrameWithFin(fin, opcode, payload) {
	const data = Buffer.isBuffer(payload) ? payload : Buffer.from(String(payload), 'utf8');
	const len = data.length;
	const mask = crypto.randomBytes(4);
	let header;
	const b0 = (fin ? 0x80 : 0x00) | (opcode & 0x0f);
	if (len < 126) {
		header = Buffer.allocUnsafe(2);
		header[0] = b0;
		header[1] = 0x80 | len;
	} else if (len < 65536) {
		header = Buffer.allocUnsafe(4);
		header[0] = b0;
		header[1] = 0x80 | 126;
		header.writeUInt16BE(len, 2);
	} else {
		header = Buffer.allocUnsafe(10);
		header[0] = b0;
		header[1] = 0x80 | 127;
		header.writeBigUInt64BE(BigInt(len), 2);
	}
	const masked = Buffer.allocUnsafe(len);
	for (let i = 0; i < len; i++) masked[i] = data[i] ^ mask[i & 3];
	return Buffer.concat([header, mask, masked]);
}

test('ws upgrade allows absent or loopback Origin and rejects non-loopback Origins with 403', async () => {
	const pulse = await startLivePulseWs({ port: 0, intervalMs: 500 });
	try {
		for (const okOrigin of [null, 'http://localhost', 'http://localhost:3000', 'https://127.0.0.1:8443', 'http://[::1]:5173']) {
			const hdrs = okOrigin === null ? [] : [`Origin: ${okOrigin}`];
			const status = await rawUpgradeAttempt(pulse.wsUrl, hdrs);
			assert.match(status, /^HTTP\/1\.1 101 /, `expected 101 for ${okOrigin}`);
		}
		for (const badOrigin of ['https://evil.example', 'http://localhost.evil.example', 'http://127.0.0.1.evil.example', 'null', 'file://', 'ws://localhost:8080', '']) {
			const status = await rawUpgradeAttempt(pulse.wsUrl, [`Origin: ${badOrigin}`]);
			assert.match(status, /^HTTP\/1\.1 403 /, `expected 403 for ${JSON.stringify(badOrigin)}`);
		}
	} finally {
		await pulse.close();
	}
});

test('ws enforces cumulative MAX_PAYLOAD_BYTES across continuation frames and closes with 1009', async () => {
	const { createWebSocketServer, MAX_PAYLOAD_BYTES } = await import('../../demo-servers/lib/ws.mjs');
	const messages = [];
	const server = http.createServer();
	const wss = createWebSocketServer({
		onConnection(ws) {
			ws.on('message', (m) => messages.push(m));
		},
	});
	server.on('upgrade', (req, socket, head) => wss.handleUpgrade(req, socket, head));
	await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
	const { port } = server.address();
	const key = crypto.randomBytes(16).toString('base64');
	const socket = net.createConnection({ host: '127.0.0.1', port });

	try {
		const closeFrame = await new Promise((resolve, reject) => {
			let raw = Buffer.alloc(0);
			let upgraded = false;
			socket.on('error', reject);
			socket.on('connect', () => {
				socket.write([
					'GET /ws HTTP/1.1',
					`Host: 127.0.0.1:${port}`,
					'Upgrade: websocket',
					'Connection: Upgrade',
					`Sec-WebSocket-Key: ${key}`,
					'Sec-WebSocket-Version: 13',
					'',
					'',
				].join('\r\n'));
			});
			socket.on('data', (chunk) => {
				raw = Buffer.concat([raw, chunk]);
				if (!upgraded) {
					const sep = raw.indexOf('\r\n\r\n');
					if (sep === -1) return;
					raw = raw.subarray(sep + 4);
					upgraded = true;
					const halfPlus = Math.floor(MAX_PAYLOAD_BYTES / 2) + 1024;
					socket.write(encodeClientFrameWithFin(false, 0x1, Buffer.alloc(halfPlus, 0x61)));
					socket.write(encodeClientFrameWithFin(true, 0x0, Buffer.alloc(halfPlus, 0x62)));
				}
				const f = tryReadServerFrame(raw);
				if (f) {
					raw = raw.subarray(f.bytesConsumed);
					if (f.opcode === 0x8) resolve(f);
				}
			});
		});
		assert.equal(closeFrame.opcode, 0x8);
		assert.equal(closeFrame.payload.readUInt16BE(0), 1009);
		assert.equal(messages.length, 0);
	} finally {
		socket.destroy();
		wss.closeAll();
		await new Promise((resolve) => server.close(resolve));
	}
});
