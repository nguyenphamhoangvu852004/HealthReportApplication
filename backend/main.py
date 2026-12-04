from pathlib import PurePath

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from services import process_csv

app = FastAPI(title="Health Report API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    return {"message": "Backend FastAPI đã kết nối!"}


@app.post("/upload-csv")
async def upload_csv(request: Request, filename: str):
    if PurePath(filename).suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail="Chỉ chấp nhận tệp .csv.")

    content = await request.body()
    if not content:
        raise HTTPException(status_code=400, detail="Tệp CSV đang trống.")

    try:
        result = process_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"filename": PurePath(filename).name, **result}
