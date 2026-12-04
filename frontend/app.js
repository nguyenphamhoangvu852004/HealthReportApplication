const API_URL = "http://127.0.0.1:8000";
const status = document.querySelector("#status");
const importButton = document.querySelector("#import-csv");
const fileInput = document.querySelector("#csv-file");
const fileName = document.querySelector("#file-name");
const resultsSection = document.querySelector("#results-section");
const summary = document.querySelector("#summary");
const recordsBody = document.querySelector("#records");
const previewSection = document.querySelector("#preview-section");
const previewFrame = document.querySelector("#pdf-preview");
const reportStatus = document.querySelector("#report-status");
const downloadButton = document.querySelector("#download-pdf");
const closePreviewButton = document.querySelector("#close-preview");
let currentUploadId = null;
let activeRecord = null;
let previewUrl = null;

fetch(`${API_URL}/`)
  .then((response) => {
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  })
  .then((data) => { status.textContent = data.message; })
  .catch(() => { status.textContent = "Chưa kết nối được backend. Hãy chạy FastAPI ở cổng 8000."; });

importButton.addEventListener("click", () => fileInput.click());

fileInput.addEventListener("change", async () => {
  const file = fileInput.files[0];
  if (!file) return;

  if (!file.name.toLowerCase().endsWith(".csv")) {
    status.textContent = "Vui lòng chọn tệp có đuôi .csv.";
    fileInput.value = "";
    return;
  }

  fileName.textContent = file.name;
  status.textContent = "Đang tải và xử lý CSV…";
  importButton.disabled = true;
  previewSection.hidden = true;

  try {
    const response = await fetch(
      `${API_URL}/upload-csv?filename=${encodeURIComponent(file.name)}`,
      { method: "POST", headers: { "Content-Type": "text/csv" }, body: file },
    );
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Không thể xử lý CSV.");
    currentUploadId = result.upload_id;
    showResults(result);
    status.textContent = `Đã xử lý ${result.filename}.`;
  } catch (error) {
    status.textContent = error.message || "Không thể kết nối backend.";
    resultsSection.hidden = true;
  } finally {
    importButton.disabled = false;
  }
});

function addCell(row, text, className = "") {
  const cell = document.createElement("td");
  cell.textContent = text ?? "—";
  if (className) cell.className = className;
  row.append(cell);
  return cell;
}

function showResults(result) {
  const counts = result.counts;
  summary.textContent = `Tổng ${result.total} hồ sơ · Sẵn sàng: ${counts["Sẵn sàng"]} · Thiếu dữ liệu: ${counts["Thiếu dữ liệu"]} · Cần kiểm tra lại: ${counts["Cần kiểm tra lại"]}`;
  recordsBody.replaceChildren();

  for (const record of result.records) {
    const row = document.createElement("tr");
    const patient = record.patient || {};
    addCell(row, patient.client_code || `Dòng ${record.row_number}`);
    addCell(row, patient.full_name || "—");
    addCell(row, record.sample_date || "—");
    const statusClass = record.status === "Sẵn sàng" ? "status-ready"
      : record.status === "Thiếu dữ liệu" ? "status-missing" : "status-review";
    addCell(row, record.status, statusClass);

    const detailCell = document.createElement("td");
    const details = [...(record.missing || []).map((name) => `Thiếu: ${name}`), ...(record.issues || [])];
    if (details.length) {
      const list = document.createElement("ul");
      list.className = "detail-list";
      for (const detail of details) {
        const item = document.createElement("li");
        item.textContent = detail;
        list.append(item);
      }
      detailCell.append(list);
    } else {
      detailCell.textContent = "Đủ dữ liệu, chỉ số trong miền hợp lý.";
    }
    row.append(detailCell);
    addCell(row, record.biological_age == null ? "—" : `${record.biological_age} tuổi`);

    const reportCell = document.createElement("td");
    if (record.status === "Sẵn sàng") {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "report-button";
      button.textContent = "Xem báo cáo";
      button.addEventListener("click", () => openPreview(record));
      reportCell.append(button);
    } else {
      reportCell.textContent = "Chưa khả dụng";
    }
    row.append(reportCell);
    recordsBody.append(row);
  }
  resultsSection.hidden = false;
}

async function fetchPdf(action) {
  if (!currentUploadId || !activeRecord) throw new Error("Hãy nhập lại CSV để tạo báo cáo.");
  const url = `${API_URL}/reports/${encodeURIComponent(currentUploadId)}/${activeRecord.row_number}/${action}.pdf`;
  const response = await fetch(url);
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    const detail = errorBody.detail;
    const message = typeof detail === "string" ? detail : detail?.message;
    throw new Error(message || "Không thể tạo báo cáo.");
  }
  return response.blob();
}

async function openPreview(record) {
  activeRecord = record;
  previewSection.hidden = false;
  reportStatus.textContent = "Đang tạo bản xem trước…";
  previewFrame.removeAttribute("src");
  previewSection.scrollIntoView({ behavior: "smooth", block: "start" });
  try {
    const pdf = await fetchPdf("preview");
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(pdf);
    previewFrame.src = previewUrl;
    reportStatus.textContent = "Bản xem trước báo cáo.";
  } catch (error) {
    reportStatus.textContent = error.message;
  }
}

downloadButton.addEventListener("click", async () => {
  reportStatus.textContent = "Đang tạo PDF…";
  downloadButton.disabled = true;
  try {
    const pdf = await fetchPdf("download");
    const url = URL.createObjectURL(pdf);
    const code = (activeRecord.patient.client_code || "ho-so").replace(/[^A-Za-z0-9_-]/g, "_");
    const date = (activeRecord.sample_date || "ngay-lay-mau").replace(/[^0-9-]/g, "");
    const link = document.createElement("a");
    link.href = url;
    link.download = `${code}_${date}.pdf`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    reportStatus.textContent = "Đã tải báo cáo PDF.";
  } catch (error) {
    reportStatus.textContent = error.message;
  } finally {
    downloadButton.disabled = false;
  }
});

closePreviewButton.addEventListener("click", () => {
  previewSection.hidden = true;
  previewFrame.removeAttribute("src");
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  activeRecord = null;
});
