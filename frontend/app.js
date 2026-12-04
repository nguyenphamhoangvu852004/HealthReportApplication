const API_URL = "http://127.0.0.1:8000";
const status = document.querySelector("#status");
const importButton = document.querySelector("#import-csv");
const fileInput = document.querySelector("#csv-file");
const fileName = document.querySelector("#file-name");
const resultsSection = document.querySelector("#results-section");
const summary = document.querySelector("#summary");
const recordsBody = document.querySelector("#records");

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
  try {
    const response = await fetch(`${API_URL}/upload-csv?filename=${encodeURIComponent(file.name)}`, {
      method: "POST", headers: { "Content-Type": "text/csv" }, body: file,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Không thể xử lý CSV.");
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
    recordsBody.append(row);
  }
  resultsSection.hidden = false;
}
