#!/usr/bin/env node
// Start all three local demo servers for Bolt live starter packs.
import { pathToFileURL } from 'node:url';
import { startServer as startLivePulseWs } from './live-pulse-ws.mjs';
import { startServer as startHermesSse } from './hermes-sse.mjs';
import { startServer as startAcpAgent } from './acp-agent.mjs';

/** Start live-pulse-ws, hermes-sse, and acp-agent together. */
export async function startAll({
	host = '127.0.0.1',
	wsPort = 18644,
	hermesPort = 18642,
	acpPort = 18643,
	intervalMs = 1500,
} = {}) {
	const started = [];
	try {
		const livePulse = await startLivePulseWs({ host, port: wsPort, intervalMs });
		started.push(livePulse);
		const hermes = await startHermesSse({ host, port: hermesPort });
		started.push(hermes);
		const acp = await startAcpAgent({ host, port: acpPort });
		started.push(acp);

		async function close() {
			await Promise.allSettled(started.map((srv) => srv.close()));
		}

		return { livePulse, hermes, acp, close };
	} catch (err) {
		await Promise.allSettled(started.map((srv) => srv.close()));
		throw err;
	}
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
	const all = await startAll();
	console.log('Bolt demo servers ready:');
	console.log(`  live-pulse-ws     ${all.livePulse.wsUrl}  (chip: =live-pulse-ws)`);
	console.log(`  live-metrics-http ${all.livePulse.url}/api/metrics  (chip: =live-metrics-http)`);
	console.log(`  hermes-sse        ${all.hermes.url}/v1/chat/completions  (chip: /hermes-live)`);
	console.log(`  acp-agent         ${all.acp.wsUrl}  (chip: /acp-agent-live)`);
	console.log('Press Ctrl+C to stop all servers.');

	let closing = false;
	const shutdown = async () => {
		if (closing) return;
		closing = true;
		console.log('\nStopping Bolt demo servers...');
		await all.close();
		process.exit(0);
	};

	process.on('SIGINT', shutdown);
	process.on('SIGTERM', shutdown);
}
