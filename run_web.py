"""Start the web dashboard."""
import os
import uvicorn
from job_finder.logger import attach_uvicorn_file_logger

HOST = os.getenv("SERVER_HOST", "127.0.0.1")
PORT = int(os.getenv("SERVER_PORT", "8000"))

if __name__ == "__main__":
    attach_uvicorn_file_logger()
    uvicorn.run("job_finder.web.app:app", host=HOST, port=PORT, reload=False)
