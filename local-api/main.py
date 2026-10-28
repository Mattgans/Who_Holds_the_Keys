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

