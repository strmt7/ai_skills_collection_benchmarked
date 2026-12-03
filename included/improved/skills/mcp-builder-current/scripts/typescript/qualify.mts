import { strict as assert } from 'node:assert';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

import { Client } from '@modelcontextprotocol/client';
import { StdioClientTransport } from '@modelcontextprotocol/client/stdio';
import { McpServer } from '@modelcontextprotocol/server';
import { serveStdio } from '@modelcontextprotocol/server/stdio';
import * as z from 'zod/v4';

function createServer(): McpServer {
    const server = new McpServer(
        { name: 'local-arithmetic', version: '1.0.0' },
        { capabilities: { tools: {} } },
    );
    server.registerTool(
        'sum',
        {
            description: 'Sum a bounded list of integers',
            inputSchema: z.object({ values: z.array(z.number().int()).max(16) }),
            outputSchema: z.object({ sum: z.number().int() }),
        },
        async ({ values }) => {
            const result = { sum: values.reduce((total, value) => total + value, 0) };
            return { structuredContent: result, content: [{ type: 'text', text: JSON.stringify(result) }] };
        },
    );
    server.registerTool('fail', { description: 'Return a controlled error' }, async () => ({
        isError: true,
        content: [{ type: 'text', text: 'fixture error' }],
    }));
    return server;
}

async function qualify(modern: boolean): Promise<void> {
    const client = new Client(
        { name: 'local-contract-check', version: '1.0.0' },
        modern ? { versionNegotiation: { mode: { pin: '2026-07-28' } } } : undefined,
    );
    const transport = new StdioClientTransport({
        command: process.execPath,
        args: [fileURLToPath(import.meta.url), '--server'],
    });
    try {
        await client.connect(transport, { timeout: 5000 });
        const protocol = client.getNegotiatedProtocolVersion();
        assert.equal(client.getProtocolEra(), modern ? 'modern' : 'legacy');
        assert.equal(protocol, modern ? '2026-07-28' : '2025-11-25');
        const listing = await client.listTools(undefined, { timeout: 3000 });
        assert.deepEqual(listing.tools.map(tool => tool.name).sort(), ['fail', 'sum']);
        const success = await client.callTool({ name: 'sum', arguments: { values: [2, -1, 3] } }, { timeout: 3000 });
        assert.deepEqual(success.structuredContent, { sum: 4 });
        assert.equal(success.content?.[0]?.type, 'text');
        assert.equal(Boolean(success.isError), false);
        const failure = await client.callTool({ name: 'fail', arguments: {} }, { timeout: 3000 });
        assert.equal(failure.isError, true);
        const source = await readFile(new URL(import.meta.url));
        console.log(JSON.stringify({ protocol, era: client.getProtocolEra(), toolCount: listing.tools.length,
            structuredSum: 4, errorPreserved: true, scriptSha256: createHash('sha256').update(source).digest('hex') }));
    } finally {
        await client.close();
    }
}

const mode = process.argv[2];
if (mode === '--server') {
    serveStdio(createServer, { legacy: 'serve' });
} else {
    assert(mode === '--modern' || mode === '--legacy', 'Select --modern or --legacy');
    await qualify(mode === '--modern');
}
