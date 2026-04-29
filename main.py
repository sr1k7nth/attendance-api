from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from scrapper import scrape_attendance

app = FastAPI(title="JSSATEB Attendance API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this to your frontend domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginRequest(BaseModel):
    uid: str
    password: str


@app.get("/")
def root():
    return {"status": "Attendance API is running"}


@app.post("/attendance")
async def get_attendance(request: LoginRequest):
    try:
        result = await scrape_attendance(request.uid, request.password)
        if result is None:
            raise HTTPException(status_code=401, detail="Invalid USN or password")
        return {"success": True, "data": result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scraping failed: {str(e)}")