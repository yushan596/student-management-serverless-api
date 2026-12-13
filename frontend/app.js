const apiBaseUrlInput = document.getElementById("apiBaseUrl");
const apiKeyInput = document.getElementById("apiKey");
const statusMsg = document.getElementById("statusMsg");
const tableBody = document.getElementById("studentTableBody");
const studentForm = document.getElementById("studentForm");
let editingId = null;

apiBaseUrlInput.value =
  localStorage.getItem("apiBaseUrl") ||
  "https://6rd9hl7qzh.execute-api.us-east-1.amazonaws.com/prod";
apiKeyInput.value = localStorage.getItem("apiKey") || "";

function showStatus(text, isError = false) {
  statusMsg.textContent = text;
  statusMsg.className = "status-msg " + (isError ? "error" : "ok");
}

function getHeaders() {
  return {
    "Content-Type": "application/json",
    "x-api-key": apiKeyInput.value.trim(),
  };
}

function getBaseUrl() {
  return apiBaseUrlInput.value.trim().replace(/\/+$/, "");
}

document.getElementById("saveConfigBtn").addEventListener("click", () => {
  localStorage.setItem("apiBaseUrl", getBaseUrl());
  localStorage.setItem("apiKey", apiKeyInput.value.trim());
  showStatus("Saved API config to localStorage.");
});

async function loadStudents() {
  const base = getBaseUrl();
  if (!base) return showStatus("Please enter API Base URL first.", true);

  const major = document.getElementById("filterMajor").value.trim();
  const status = document.getElementById("filterStatus").value;
  const params = new URLSearchParams();
  if (major) params.set("major", major);
  else if (status) params.set("status", status);

  const url = `${base}/students${params.toString() ? "?" + params.toString() : ""}`;
  try {
    const res = await fetch(url, { headers: getHeaders() });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || data.message || `HTTP ${res.status}`);

    renderTable(data.items || []);
    showStatus(`Loaded ${data.count ?? 0} students (Index used: ${data.queryIndex || "N/A"}).`);
  } catch (err) {
    showStatus(`Error: ${err.message}`, true);
  }
}

function renderTable(students) {
  tableBody.innerHTML = "";
  for (const s of students) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${s.studentId}</td>
      <td>${s.fullName}</td>
      <td>${s.email}</td>
      <td>${s.major}</td>
      <td><span class="badge">${s.status}</span></td>
      <td>${s.gpa ?? "-"}</td>
      <td>
        <button class="btn small" onclick='editStudent(${JSON.stringify(s)})'>Edit</button>
        <button class="btn small danger" onclick="deleteStudent('${s.studentId}')">Delete</button>
      </td>
    `;
    tableBody.appendChild(tr);
  }
}

window.editStudent = (s) => {
  editingId = s.studentId;
  document.getElementById("studentId").value = s.studentId;
  document.getElementById("studentId").disabled = true;
  document.getElementById("fullName").value = s.fullName;
  document.getElementById("email").value = s.email;
  document.getElementById("major").value = s.major;
  document.getElementById("status").value = s.status;
  document.getElementById("gpa").value = s.gpa ?? "";
  document.getElementById("formTitle").textContent = `2. Updating Student: ${s.studentId}`;
};

window.deleteStudent = async (id) => {
  if (!confirm(`Delete student ${id}?`)) return;
  try {
    const res = await fetch(`${getBaseUrl()}/students/${encodeURIComponent(id)}`, {
      method: "DELETE",
      headers: getHeaders(),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    showStatus(`Deleted student ${id}.`);
    loadStudents();
  } catch (err) {
    showStatus(`Delete failed: ${err.message}`, true);
  }
};

function resetForm() {
  editingId = null;
  studentForm.reset();
  document.getElementById("studentId").disabled = false;
  document.getElementById("formTitle").textContent = "2. Add / Update Student";
}

document.getElementById("resetFormBtn").addEventListener("click", resetForm);
document.getElementById("loadBtn").addEventListener("click", loadStudents);

if (apiBaseUrlInput.value && apiKeyInput.value) {
  loadStudents();
}

studentForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    studentId: document.getElementById("studentId").value.trim(),
    fullName: document.getElementById("fullName").value.trim(),
    email: document.getElementById("email").value.trim(),
    major: document.getElementById("major").value.trim(),
    status: document.getElementById("status").value,
  };
  const gpaVal = document.getElementById("gpa").value;
  if (gpaVal !== "") payload.gpa = parseFloat(gpaVal);

  const isEdit = Boolean(editingId);
  const url = isEdit
    ? `${getBaseUrl()}/students/${encodeURIComponent(editingId)}`
    : `${getBaseUrl()}/students`;

  try {
    const res = await fetch(url, {
      method: isEdit ? "PUT" : "POST",
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || JSON.stringify(data.details) || `HTTP ${res.status}`);
    showStatus(isEdit ? `Updated ${editingId}` : `Created ${payload.studentId}`);
    resetForm();
    loadStudents();
  } catch (err) {
    showStatus(`Save failed: ${err.message}`, true);
  }
});
