# MCP connectors for Max AI

Max AI supports remote MCP servers over **Streamable HTTP**.

## Configure a trusted server

Set the Railway API service variable `MCP_SERVERS_JSON` to a JSON array:

```json
[
  {
    "name": "my-tools",
    "url": "https://mcp.example.com/mcp",
    "headers": {
      "Authorization": "Bearer REPLACE_WITH_SERVER_TOKEN"
    }
  }
]
```

Keep server credentials in Railway Variables. Never commit tokens to Git or send them in chat. Endpoint URLs must use HTTPS and resolve to public IP addresses. Redirects are disabled.

After redeployment, inspect connected tools:

```bash
curl https://max-ai-api-production.up.railway.app/v1/mcp/tools \
  -H "Authorization: Bearer YOUR_MAX_AI_API_KEY"
```

## Safety model

- Max AI discovers tools from configured MCP servers and passes their schemas to the model.
- Only tools declaring MCP annotation `readOnlyHint: true` may execute automatically.
- Mutating tools are deliberately blocked pending a future explicit approval workflow.
- Server configuration is currently managed by the operator through Railway Variables; there is not yet a self-service plugin marketplace or per-user connection UI.
- This first connector release supports remote Streamable HTTP only. Local stdio MCP servers are not spawned by the production API.

## Compatibility

MCP servers should implement the Streamable HTTP transport and support the negotiated protocol version. Tool schemas should use JSON Schema. Keep each server narrowly scoped and use least-privilege credentials.
