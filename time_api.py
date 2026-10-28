from fastapi import FastAPI
from datetime import datetime
from fastapi.responses import FileResponse
from pydantic import BaseModel
from fastapi import HTTPException

app = FastAPI()

from fastapi import FastAPI
from datetime import datetime
from pydantic import BaseModel
from fastapi import HTTPException

app = FastAPI()

@app.get("/")
def get_home():
    return {
        "message": "Welcome to the time API"
    }

@app.get("/api/time")
def get_time():
    return {
        "message": f"Current time is {datetime.now()}"
    }

@app.get("/light")
def get_light_page():
    return FileResponse("pages/light.html")

light_on = False

@app.get("/api/light")
def get_light():
    return {"on": light_on, "message": "Light status retrieved"}

@app.post("/light/on")
def turn_on():
    global light_on
    light_on = True
    return {"on": True, "message": "Light turned on"}


@app.post("/light/off")
def turn_off():
    global light_on
    light_on = False
    return {"on": False, "message": "Light turned off"}

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "time_api:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )

