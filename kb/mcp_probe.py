"""Call tools on an MCP server (stdio) from the command line: python mcp_probe.py '<json command list>' tool '{"arg":1}' ..."""
import asyncio, json, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    cmd = json.loads(sys.argv[1])
    params = StdioServerParameters(command=cmd[0], args=cmd[1:])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            if len(sys.argv) == 2:
                for t in (await s.list_tools()).tools:
                    print(t.name, json.dumps(t.input_schema.get("properties", {}))[:300])
                return
            for i in range(2, len(sys.argv), 2):
                try:
                    res = await s.call_tool(sys.argv[i], json.loads(sys.argv[i + 1]))
                    txt = "\n".join(getattr(c, "text", "") for c in res.content)
                    print(f"=== {sys.argv[i]} {sys.argv[i+1]} error={res.is_error}\n{txt[:900]}\n")
                except Exception as e:
                    print(f"=== {sys.argv[i]} FAILED: {str(e)[:300]}\n")

asyncio.run(main())
