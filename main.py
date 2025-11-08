from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from service import GoogleTaskService
from fastapi.responses import FileResponse, JSONResponse
from constants import TASK_LIST_ID, AUTHORIZATION_CODE, BACKEND_SERVICE_URL, DEFAULT_PORT, SERVER_NAME, SERVER_VERSION
import yaml
import os
import sys
import asyncio
import json
import time

app = FastAPI(
    title="Google Tasks MCP Server",
    description="MCP server for Google Tasks integration",
    version=SERVER_VERSION
)
service = GoogleTaskService(BACKEND_SERVICE_URL)

# Token session storage
token_session = {
    "access_token": None,
    "refresh_token": None,
    "expires_at": None,
    "token_type": None
}

def is_token_valid():
    """Check if the current token is valid and not expired."""
    if not token_session["access_token"]:
        return False
    
    if token_session["expires_at"]:
        current_time = time.time()
        # Add 60 second buffer before expiration
        return current_time < (token_session["expires_at"] - 60)
    
    return True

def save_token_to_session(token_response):
    """Save token information to session."""
    global token_session
    
    if "access_token" in token_response:
        token_session["access_token"] = token_response["access_token"]
        token_session["token_type"] = token_response.get("token_type", "Bearer")
        
        # Calculate expiration time
        expires_in = token_response.get("expires_in", 3600)  # Default 1 hour
        token_session["expires_at"] = time.time() + expires_in
        
        # Save refresh token if available
        if "refresh_token" in token_response:
            token_session["refresh_token"] = token_response["refresh_token"]
        
        print(f"Token saved to session. Expires at: {token_session['expires_at']}", file=sys.stderr)
        return True
    
    return False

async def get_valid_access_token():
    """Get a valid access token, using cached token or fetching a new one."""
    
    # Check if we have a valid cached token
    if is_token_valid():
        print("Using cached access token", file=sys.stderr)
        return token_session["access_token"]
    
    # If AUTHORIZATION_CODE looks like an access token (starts with ya29.), use it directly
    if AUTHORIZATION_CODE.startswith("ya29."):
        print("Using provided access token from constants", file=sys.stderr)
        # Save it to session for future use
        token_session["access_token"] = AUTHORIZATION_CODE
        token_session["expires_at"] = time.time() + 3600  # Assume 1 hour expiry
        return AUTHORIZATION_CODE
    
    # Otherwise, try to exchange the authorization code for an access token
    try:
        print("Fetching new access token using authorization code", file=sys.stderr)
        token_response = await app.state.loop.run_in_executor(None, service.get_token, AUTHORIZATION_CODE)
        
        if "access_token" in token_response:
            save_token_to_session(token_response)
            print("Successfully obtained and cached new access token", file=sys.stderr)
            return token_session["access_token"]
        else:
            print(f"Error getting token: {token_response}", file=sys.stderr)
            return None
    except Exception as e:
        print(f"Exception getting token: {str(e)}", file=sys.stderr)
        return None

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

class TaskPayload(BaseModel):
    title: str
    notes: str = ""
    due: str = None

@app.on_event("startup")
async def app_startup():
    """Initialize the application state."""
    print("Starting Google Tasks MCP server...", file=sys.stderr)
    app.state.loop = asyncio.get_running_loop()
    await generate_openapi_files()
    print("Server initialized and ready", file=sys.stderr)


@app.post("/initialize")
async def initialize(request: Request):
    """MCP initialize endpoint"""
    try:
        payload = await request.json()
        method = payload.get("method")
        request_id = payload.get("id")
        
        if method == "initialize":
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "capabilities": {"notifications": True}
                }
            })
        
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"Method '{method}' not implemented"}
        })
    except Exception as e:
        return JSONResponse({
            "jsonrpc": "2.0",
            "error": {"code": -32000, "message": f"Internal error: {str(e)}"}
        })

async def generate_openapi_files():
    """Generate openapi.yaml and mcp.json."""
    openapi_schema = app.openapi()

    # Save OpenAPI YAML
    yaml_path = os.path.join(os.path.dirname(__file__), "openapi.yaml")
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(openapi_schema, f, allow_unicode=True, sort_keys=False)

    # Determine port from command line args
    port = 8085  # Default port
    for i, arg in enumerate(sys.argv):
        if arg == "--port" and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])
            break

    # Save MCP JSON
    base_url = f"http://127.0.0.1:{port}"
    mcp_data = {
        "schema_version": "1.0",
        "name": app.title,
        "description": app.description,
        "version": app.version,
        "servers": [{"url": base_url}],
        "openapi": {"url": f"{base_url}/openapi.yaml"},
        "contact": None,
    }

    wellknown_dir = os.path.join(os.path.dirname(__file__), ".well-known")
    os.makedirs(wellknown_dir, exist_ok=True)
    jsonpath = os.path.join(wellknown_dir, "mcp.json")

    with open(jsonpath, "w", encoding="utf-8") as f:
        yaml.safe_dump(mcp_data, f, sort_keys=False)




# Health and configuration endpoints
@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok"}

@app.get("/openapi.yaml", include_in_schema=False)
def get_openapi_yaml():
    """Serve openapi.yaml file."""
    path = os.path.join(os.getcwd(), "openapi.yaml")
    if os.path.exists(path):
        return FileResponse(path, media_type="application/yaml")
    return {"error": "openapi.yaml not found"}

@app.get("/.well-known/mcp.json", include_in_schema=False)
def get_mcp_json():
    """Serve MCP configuration."""
    path = os.path.join(os.getcwd(), ".well-known/mcp.json")
    if os.path.exists(path):
        return FileResponse(path, media_type="application/json")
    return {"error": "mcp.json not found"}



# Google Tasks API endpoints
@app.get("/gettoken")
async def get_token(code: str):
    """Get OAuth token using authorization code."""
    token_response = await app.state.loop.run_in_executor(None, service.get_token, code)
    
    # Save the token to session if successful
    if "access_token" in token_response:
        save_token_to_session(token_response)
    
    return token_response

@app.get("/token-status")
async def token_status():
    """Get current token status."""
    return {
        "has_token": token_session["access_token"] is not None,
        "is_valid": is_token_valid(),
        "expires_at": token_session["expires_at"],
        "token_type": token_session["token_type"]
    }

@app.post("/clear-session")
async def clear_session():
    """Clear the current token session."""
    global token_session
    token_session = {
        "access_token": None,
        "refresh_token": None,
        "expires_at": None,
        "token_type": None
    }
    return {"message": "Session cleared successfully"}

@app.post("/createtask")
async def create_task(payload: TaskPayload):
    """Create a new task."""
    access_token = await get_valid_access_token()
    if not access_token:
        return {"error": "Failed to get access token"}
    return await app.state.loop.run_in_executor(None, service.create_task, TASK_LIST_ID, access_token, payload.dict())

@app.patch("/updatetask")
async def update_task(taskId: str, payload: TaskPayload):
    """Update an existing task."""
    access_token = await get_valid_access_token()
    if not access_token:
        return {"error": "Failed to get access token"}
    return await app.state.loop.run_in_executor(None, service.update_task, TASK_LIST_ID, taskId, access_token, payload.dict())

@app.delete("/deletetask")
async def delete_task(taskId: str):
    """Delete a task."""
    access_token = await get_valid_access_token()
    if not access_token:
        return {"error": "Failed to get access token"}
    return await app.state.loop.run_in_executor(None, service.delete_task, TASK_LIST_ID, taskId, access_token)
