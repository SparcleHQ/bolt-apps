// Zero-dependency RFC 6455 WebSocket upgrade and framing helper (node:crypto only for handshake).
import crypto from 'node:crypto';
import { EventEmitter } from 'node:events';

const WS_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11';
const OPCODE_CONT = 0x0;
const OPCODE_TEXT = 0x1;
const OPCODE_BINARY = 0x2;
const OPCODE_CLOSE = 0x8;
const OPCODE_PING = 0x9;
const OPCODE_PONG = 0xa;
export const MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;
const ALLOWED_ORIGIN_RE = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?$/i;

function isAllowedOrigin(origin) {
	if (origin === undefined) return true;
	if (typeof origin !== 'string') return false;
	const trimmed = origin.trim();
	if (!ALLOWED_ORIGIN_RE.test(trimmed)) return false;
	try {
		const url = new URL(trimmed);
		return (url.protocol === 'http:' || url.protocol === 'https:')
			&& !url.username && !url.password
			&& (url.hostname === 'localhost' || url.hostname === '127.0.0.1' || url.hostname === '[::1]');
	} catch {
		return false;
	}
}

/** Compute the RFC 6455 Sec-WebSocket-Accept header value for a client key. */
export function computeAcceptKey(secWebSocketKey) {
	return crypto.createHash('sha1').update(`${secWebSocketKey}${WS_GUID}`).digest('base64');
}

/** Encode a single unmasked server-to-client WebSocket frame. */
export function encodeFrame(opcode, payload = Buffer.alloc(0)) {
	const data = Buffer.isBuffer(payload) ? payload : Buffer.from(String(payload), 'utf8');
	const len = data.length;
	let header;
	if (len < 126) {
		header = Buffer.allocUnsafe(2);
		header[0] = 0x80 | (opcode & 0x0f);
		header[1] = len;
	} else if (len < 65536) {
		header = Buffer.allocUnsafe(4);
		header[0] = 0x80 | (opcode & 0x0f);
		header[1] = 126;
		header.writeUInt16BE(len, 2);
	} else {
		header = Buffer.allocUnsafe(10);
		header[0] = 0x80 | (opcode & 0x0f);
		header[1] = 127;
		header.writeBigUInt64BE(BigInt(len), 2);
	}
	return len === 0 ? header : Buffer.concat([header, data]);
}

function encodeClosePayload(code = 1000, reason = '') {
	const reasonBuf = reason ? Buffer.from(String(reason), 'utf8') : Buffer.alloc(0);
	const buf = Buffer.allocUnsafe(2 + reasonBuf.length);
	buf.writeUInt16BE(code, 0);
	if (reasonBuf.length > 0) reasonBuf.copy(buf, 2);
	return buf;
}

function tryReadFrame(buf) {
	if (buf.length < 2) return null;
	const b0 = buf[0];
	const b1 = buf[1];
	const fin = (b0 & 0x80) !== 0;
	const opcode = b0 & 0x0f;
	const masked = (b1 & 0x80) !== 0;
	let payloadLen = b1 & 0x7f;
	let offset = 2;

	if (payloadLen === 126) {
		if (buf.length < 4) return null;
		payloadLen = buf.readUInt16BE(2);
		offset = 4;
	} else if (payloadLen === 127) {
		if (buf.length < 10) return null;
		const bigLen = buf.readBigUInt64BE(2);
		if (bigLen > BigInt(MAX_PAYLOAD_BYTES)) {
			throw new RangeError(`WebSocket frame exceeds ${MAX_PAYLOAD_BYTES} bytes`);
		}
		payloadLen = Number(bigLen);
		offset = 10;
	}

	if (payloadLen > MAX_PAYLOAD_BYTES) {
		throw new RangeError(`WebSocket frame exceeds ${MAX_PAYLOAD_BYTES} bytes`);
	}

	let maskKey = null;
	if (masked) {
		if (buf.length < offset + 4) return null;
		maskKey = buf.subarray(offset, offset + 4);
		offset += 4;
	}

	if (buf.length < offset + payloadLen) return null;

	const payload = Buffer.from(buf.subarray(offset, offset + payloadLen));
	if (maskKey) {
		for (let i = 0; i < payload.length; i++) {
			payload[i] ^= maskKey[i & 3];
		}
	}

	return {
		fin,
		opcode,
		masked,
		payload,
		bytesConsumed: offset + payloadLen,
	};
}

/** Represents a single accepted server-side WebSocket connection. */
export class WebSocketConnection extends EventEmitter {
	#socket;
	#buffer = Buffer.alloc(0);
	#fragOpcode = null;
	#fragChunks = [];
	#fragBytes = 0;
	#closeSent = false;
	#closed = false;

	constructor(socket, head = Buffer.alloc(0)) {
		super();
		this.#socket = socket;
		socket.setNoDelay(true);

		socket.on('data', (chunk) => this.#onData(chunk));
		socket.on('close', () => this.#markClosed());
		socket.on('end', () => {
			if (!socket.destroyed) socket.end();
			this.#markClosed();
		});
		socket.on('error', (err) => {
			if (this.listenerCount('error') > 0) this.emit('error', err);
			this.#markClosed();
		});

		if (head && head.length > 0) {
			this.#onData(head);
		}
	}

	get closed() {
		return this.#closed;
	}

	sendText(text) {
		if (this.#closed || this.#closeSent || this.#socket.destroyed) return false;
		return this.#socket.write(encodeFrame(OPCODE_TEXT, Buffer.from(String(text), 'utf8')));
	}

	sendJson(value) {
		return this.sendText(JSON.stringify(value));
	}

	sendPong(payload = Buffer.alloc(0)) {
		if (this.#closed || this.#closeSent || this.#socket.destroyed) return false;
		return this.#socket.write(encodeFrame(OPCODE_PONG, payload));
	}

	close(code = 1000, reason = '') {
		if (this.#closed || this.#socket.destroyed) return;
		if (!this.#closeSent) {
			this.#closeSent = true;
			try {
				this.#socket.write(encodeFrame(OPCODE_CLOSE, encodeClosePayload(code, reason)));
			} catch {
				// Socket may already be closing.
			}
		}
		this.#socket.end();
		const timer = setTimeout(() => {
			if (!this.#socket.destroyed) this.#socket.destroy();
		}, 50);
		timer.unref();
	}

	#markClosed() {
		if (this.#closed) return;
		this.#closed = true;
		this.#fragOpcode = null;
		this.#fragChunks = [];
		this.#fragBytes = 0;
		this.emit('close');
	}

	#onData(chunk) {
		if (this.#closed) return;
		this.#buffer = this.#buffer.length === 0 ? chunk : Buffer.concat([this.#buffer, chunk]);

		while (this.#buffer.length > 0 && !this.#closed) {
			let frame;
			try {
				frame = tryReadFrame(this.#buffer);
			} catch {
				this.close(1009, 'Message too big');
				return;
			}
			if (!frame) break;
			this.#buffer = this.#buffer.subarray(frame.bytesConsumed);

			if (!frame.masked) {
				this.close(1002, 'Client frames must be masked');
				return;
			}
			this.#handleFrame(frame);
		}
	}

	#handleFrame(frame) {
		const { fin, opcode, payload } = frame;

		if (opcode === OPCODE_PING) {
			this.sendPong(payload);
			this.emit('ping', payload);
			return;
		}
		if (opcode === OPCODE_PONG) {
			this.emit('pong', payload);
			return;
		}
		if (opcode === OPCODE_CLOSE) {
			const code = payload.length >= 2 ? payload.readUInt16BE(0) : 1000;
			const reason = payload.length > 2 ? payload.subarray(2).toString('utf8') : '';
			if (!this.#closeSent) {
				this.close(code, reason);
			} else {
				this.#socket.end();
			}
			return;
		}

		if (opcode === OPCODE_TEXT || opcode === OPCODE_BINARY) {
			if (this.#fragOpcode !== null) {
				this.#fragOpcode = null;
				this.#fragChunks = [];
				this.#fragBytes = 0;
				this.close(1002, 'Unexpected data frame during fragmented message');
				return;
			}
			if (fin) {
				this.emit('message', opcode === OPCODE_TEXT ? payload.toString('utf8') : payload, opcode);
			} else {
				this.#fragOpcode = opcode;
				this.#fragChunks = [payload];
				this.#fragBytes = payload.length;
			}
			return;
		}

		if (opcode === OPCODE_CONT) {
			if (this.#fragOpcode === null) {
				this.close(1002, 'Unexpected continuation frame');
				return;
			}
			if (this.#fragBytes + payload.length > MAX_PAYLOAD_BYTES) {
				this.#fragOpcode = null;
				this.#fragChunks = [];
				this.#fragBytes = 0;
				this.close(1009, 'Message too big');
				return;
			}
			this.#fragChunks.push(payload);
			this.#fragBytes += payload.length;
			if (fin) {
				const full = Buffer.concat(this.#fragChunks, this.#fragBytes);
				const op = this.#fragOpcode;
				this.#fragOpcode = null;
				this.#fragChunks = [];
				this.#fragBytes = 0;
				this.emit('message', op === OPCODE_TEXT ? full.toString('utf8') : full, op);
			}
			return;
		}

		this.close(1002, 'Unsupported opcode');
	}
}

/** Create a lightweight RFC 6455 WebSocket upgrade manager. */
export function createWebSocketServer({ onConnection } = {}) {
	const connections = new Set();

	function handleUpgrade(req, socket, head) {
		if (!isAllowedOrigin(req.headers.origin)) {
			socket.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n', () => {
				if (!socket.destroyed) socket.destroy();
			});
			return null;
		}
		const upgrade = String(req.headers.upgrade || '').toLowerCase();
		const key = req.headers['sec-websocket-key'];
		if (upgrade !== 'websocket' || typeof key !== 'string' || !key.trim()) {
			socket.write('HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n');
			socket.destroy();
			return null;
		}

		const accept = computeAcceptKey(key.trim());
		const responseHeaders = [
			'HTTP/1.1 101 Switching Protocols',
			'Upgrade: websocket',
			'Connection: Upgrade',
			`Sec-WebSocket-Accept: ${accept}`,
			'',
			'',
		].join('\r\n');
		socket.write(responseHeaders);

		const ws = new WebSocketConnection(socket, head);
		connections.add(ws);
		ws.on('close', () => connections.delete(ws));
		if (onConnection) onConnection(ws, req);
		return ws;
	}

	function closeAll(code = 1001, reason = 'Server shutting down') {
		for (const ws of [...connections]) {
			ws.close(code, reason);
		}
		connections.clear();
	}

	return {
		connections,
		handleUpgrade,
		closeAll,
	};
}
