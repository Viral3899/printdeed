#!/usr/bin/env python3
"""
Convenience script to run the FastAPI app with uvicorn.
"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)