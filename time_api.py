from fastapi import FastAPI
from datetime import datetime
from pydantic import BaseModel
from fastapi import HTTPException

app = FastAPI()

@app.get("/api/time")
def get_time():
    return {
        "message": f"Current time is {datetime.now()}"
    }

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "time_api:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )

