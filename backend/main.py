import time
import uuid
import os
from pathlib import PurePath

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from report_pdf import render_report_pdf, safe_report_filename
from services import process_csv

app = FastAPI(title="Health Report API")
frontend_port = os.environ.get("HEALTHREPORT_FRONTEND_PORT", "5500")
REPORT_CACHE: dict[str, tuple[float, dict]] = {}
CACHE_TTL_SECONDS = 30 * 60

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        f"http://127.0.0.1:{frontend_port}",
        f"http://localhost:{frontend_port}",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _remove_expired_uploads() -> None:
    cutoff = time.monotonic() - CACHE_TTL_SECONDS
    expired = [upload_id for upload_id, (created, _) in REPORT_CACHE.items() if created < cutoff]
    for upload_id in expired:
        REPORT_CACHE.pop(upload_id, None)


def _get_ready_record(upload_id: str, row_number: int) -> dict:
    _remove_expired_uploads()
    upload = REPORT_CACHE.get(upload_id)
    if upload is None:
        raise HTTPException(status_code=404, detail="Phiên nhập CSV đã hết hạn hoặc không tồn tại. Hãy nhập lại tệp.")

    records = upload[1]["records"]
    record = next((item for item in records if item["row_number"] == row_number), None)
    if record is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ trong tệp đã nhập.")
    if record["status"] != "Sẵn sàng":
        reasons = record.get("issues") or [f"Thiếu dữ liệu: {', '.join(record.get('missing', []))}"]
        raise HTTPException(
            status_code=409,
            detail={"message": "Chỉ hồ sơ Sẵn sàng mới lập được báo cáo.", "reasons": reasons},
        )
    return record


def _pdf_response(upload_id: str, row_number: int, disposition: str) -> Response:
    record = _get_ready_record(upload_id, row_number)
    try:
        pdf = render_report_pdf(record)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    filename = safe_report_filename(record)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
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

    _remove_expired_uploads()
    upload_id = uuid.uuid4().hex
    REPORT_CACHE[upload_id] = (time.monotonic(), result)
    return {"filename": PurePath(filename).name, "upload_id": upload_id, **result}


@app.get("/reports/{upload_id}/{row_number}/preview.pdf")
def preview_report(upload_id: str, row_number: int):
    return _pdf_response(upload_id, row_number, "inline")


@app.get("/reports/{upload_id}/{row_number}/download.pdf")
def download_report(upload_id: str, row_number: int):
    return _pdf_response(upload_id, row_number, "attachment")
