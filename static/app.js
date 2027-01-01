const college = document.getElementById("college");
const otherWrap = document.getElementById("otherCollegeWrap");
const otherInput = document.getElementById("otherCollege");
college.addEventListener("change", () => {
  const show = college.value === "Other";
  otherWrap.classList.toggle("hidden", !show);
  otherInput.required = show;
  if (!show) otherInput.value = "";
});

function setupUpload(inputId, resultId, cancelId) {
  const input = document.getElementById(inputId);
  const result = document.getElementById(resultId);
  const cancel = document.getElementById(cancelId);
  const maxBytes = 10 * 1024 * 1024;
  const allowed = ["pdf", "jpg", "jpeg", "png"];

  input.addEventListener("change", () => {
    const file = input.files[0];
    if (!file) {
      result.textContent = "No file selected";
      result.className = "file-result";
      cancel.classList.add("hidden");
      return;
    }
    const ext = file.name.split(".").pop().toLowerCase();
    let problem = "";
    if (!allowed.includes(ext)) problem = "Format not allowed. Use PDF, JPG, JPEG or PNG.";
    else if (file.size > maxBytes) problem = "File is over 10 MB. Please choose a smaller file.";
    else if (file.size === 0) problem = "This file is empty.";

    if (problem) {
      input.value = "";
      result.textContent = problem;
      result.className = "file-result invalid";
      cancel.classList.add("hidden");
      return;
    }
    result.textContent = `✓ ${file.name} · ${(file.size / (1024 * 1024)).toFixed(1)} MB`;
    result.className = "file-result valid";
    cancel.classList.remove("hidden");
  });

  cancel.addEventListener("click", () => {
    input.value = "";
    result.textContent = "No file selected";
    result.className = "file-result";
    cancel.classList.add("hidden");
  });
}
setupUpload("tenthFile", "tenthResult", "tenthCancel");
setupUpload("twelfthFile", "twelfthResult", "twelfthCancel");

const form = document.getElementById("registrationForm");
const completionCount = document.getElementById("completionCount");

function updateCompletion() {
  const fields = [...form.querySelectorAll("input[required], select[required], textarea[required]")]
    .filter((field) => field.type !== "checkbox");
  const completed = fields.filter((field) => {
    if (field.type === "file") return field.files.length > 0;
    return field.value.trim() !== "";
  }).length;
  const percent = fields.length ? Math.round((completed / fields.length) * 100) : 0;
  completionCount.textContent = `${percent}%`;
}

form.querySelectorAll("input, select, textarea").forEach((field) => {
  field.addEventListener("input", updateCompletion);
  field.addEventListener("change", updateCompletion);
});
updateCompletion();

document.getElementById("registrationForm").addEventListener("submit", (event) => {
  for (const id of ["tenthFile", "twelfthFile"]) {
    const fileInput = document.getElementById(id);
    if (!fileInput.files.length || fileInput.files[0].size > 10 * 1024 * 1024) {
      event.preventDefault();
      fileInput.closest(".upload-card").scrollIntoView({behavior: "smooth", block: "center"});
      break;
    }
  }
});
