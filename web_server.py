"""
Simple web server to serve the HTML client
"""
import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

web_app = FastAPI()

# Serve the HTML client
@web_app.get("/client")
async def serve_client():
    return FileResponse("client.html")

@web_app.get("/")
async def root():
    return {"message": "Food Ordering System is running! Visit /client for the web interface."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("web_server:web_app", host="0.0.0.0", port=8000, reload=True)