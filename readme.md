# Google Tasks MCP Server

A Model Context Protocol (MCP) server for Google Tasks integration.

## Features

- Create, update, and delete Google Tasks
- OAuth 2.0 authentication with Google
- RESTful API endpoints
- MCP protocol support

## Usage

### Start the server
```bash
uvicorn main:app --host 0.0.0.0 --port 8085
```

### API Endpoints

- `GET /gettoken?code={auth_code}` - Get OAuth access token
- `POST /createtask` - Create a new task
- `PATCH /updatetask` - Update an existing task  
- `DELETE /deletetask` - Delete a task
- `GET /health` - Health check

### Example: Create a task
```bash
curl -X POST "http://localhost:8085/createtask?accessToken={token}" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "My Task",
    "notes": "Task description",
    "due": "2025-11-04T23:59:59.000Z"
  }'
```

