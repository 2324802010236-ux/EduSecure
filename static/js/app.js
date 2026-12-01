const modal = document.getElementById("studentModal");
const form = document.getElementById("studentForm");
const tableBody = document.getElementById("studentTableBody");

const totalStudents = document.getElementById("totalStudents");
const encryptedStudents = document.getElementById("encryptedStudents");

const searchInput = document.getElementById("searchInput");
const excelFile = document.getElementById("excelFile");
const saveButton = document.getElementById("saveStudentBtn");

const adminActions = document.getElementById("adminActions");
const importButton = document.getElementById("importExcelBtn");

let students = [];
let userRole = "viewer";
let csrfToken = "";
let studentsLoaded = false;


// ========================================
// CUA SO HIEN THI DU LIEU DA GIAI MA
// ========================================

// Tao cua so bang JavaScript de khong can sua index.html
const decryptModal = document.createElement("div");
decryptModal.className = "modal-overlay";
decryptModal.hidden = true;

decryptModal.innerHTML = `
    <div class="modal" role="dialog"
         aria-modal="true"
         aria-labelledby="decryptModalTitle">

        <div class="modal-header">
            <h2 id="decryptModalTitle">
                🔓 Thông tin đã giải mã
            </h2>

            <button type="button"
                    id="closeDecryptModal"
                    class="close-btn"
                    aria-label="Đóng">×</button>
        </div>

        <p class="modal-description">
            Thông tin được khôi phục bằng DEK thông qua Vault.
            Chỉ tài khoản Admin được phép xem.
        </p>

        <div class="form-group">
            <label>Mã sinh viên</label>
            <p id="decryptedId"></p>
        </div>

        <div class="form-group">
            <label>Số điện thoại gốc</label>
            <p id="decryptedPhone"></p>
        </div>

        <div class="form-group">
            <label>Địa chỉ gốc</label>
            <p id="decryptedAddress"></p>
        </div>

        <p class="form-note">
            Dữ liệu chỉ được hiển thị tạm thời.
            Cửa sổ tự đóng sau 60 giây.
        </p>

        <div class="form-actions">
            <button type="button"
                    id="hideDecryptedBtn"
                    class="btn btn-primary">
                Đóng và ẩn dữ liệu
            </button>
        </div>
    </div>
`;

document.body.appendChild(decryptModal);

const decryptedId = document.getElementById("decryptedId");
const decryptedPhone = document.getElementById("decryptedPhone");
const decryptedAddress = document.getElementById("decryptedAddress");

let decryptTimer = null;
let decryptRequestVersion = 0;


// ========================================
// GOI API
// ========================================

async function api(url, options = {}) {
    const response = await fetch(url, {
        credentials: "same-origin",
        cache: "no-store",
        ...options
    });

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error("Máy chủ trả về dữ liệu không hợp lệ.");
    }

    if (!response.ok) {
        if (response.status === 401) {
            window.location.replace("/");
            throw new Error("Phiên đăng nhập đã hết hạn.");
        }

        let message = "Có lỗi xảy ra.";

        if (typeof data.detail === "string") {
            message = data.detail;
        } else if (Array.isArray(data.detail)) {
            message = data.detail
                .map(item => item.msg)
                .join("\n");
        }

        throw new Error(message);
    }

    return data;
}


// ========================================
// KIEM TRA PHIEN DANG NHAP
// ========================================

async function initialize() {
    try {
        const session = await api("/api/auth/me");

        userRole = session.role;
        csrfToken = session.csrf_token;

        UI.session(session);

        adminActions.style.display =
            userRole === "admin" ? "flex" : "none";

        await loadStudents();

    } catch (error) {
        UI.tableState(tableBody, 6, error.message || "Không thể xác thực phiên đăng nhập.", "error");
        UI.toast(error.message || "Không thể kết nối máy chủ.", "error");
    }
}


// ========================================
// DANG XUAT
// ========================================

document.getElementById("logoutBtn")
    .addEventListener("click", async () => {
        closeDecryptModal();

        try {
            await api("/api/auth/logout", {
                method: "POST",
                headers: {
                    "X-CSRF-Token": csrfToken
                }
            });

            window.location.replace("/");

        } catch (error) {
            UI.toast("Không thể đăng xuất: " + error.message, "error");
        }
    });


// ========================================
// TAI DANH SACH
// ========================================

async function loadStudents() {
    UI.tableState(tableBody, 6, "Đang tải hồ sơ…", "loading");
    try {
        students = await api("/api/students");
        if (!Array.isArray(students)) throw new Error("Danh sách hồ sơ không hợp lệ.");
        studentsLoaded = true;
        renderStudents();

    } catch (error) {
        students = [];
        studentsLoaded = false;
        totalStudents.textContent = "—";
        encryptedStudents.textContent = "—";
        document.getElementById("studentVisibleCount").textContent = "Chưa tải được dữ liệu";
        UI.tableState(tableBody, 6, "Không tải được danh sách. " + error.message, "error");
        UI.toast("Không tải được danh sách. " + error.message, "error");
    }
}


// ========================================
// HIEN THI DANH SACH
// ========================================

function addCell(row, value) {
    const cell = document.createElement("td");
    cell.textContent = value;
    row.appendChild(cell);
}


function renderStudents() {
    if (!studentsLoaded) return;
    const keyword = searchInput.value.trim().toLowerCase();

    const filtered = students.filter(student =>
        student.id.toLowerCase().includes(keyword) ||
        student.name.toLowerCase().includes(keyword)
    );

    tableBody.replaceChildren();
    document.getElementById("studentVisibleCount").textContent = "Hiển thị " + filtered.length + " / " + students.length + " hồ sơ";

    if (filtered.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 6;
        cell.className = "empty";

        cell.textContent = keyword
            ? "Không tìm thấy sinh viên phù hợp."
            : "Chưa có hồ sơ sinh viên.";

        row.appendChild(cell);
        tableBody.appendChild(row);
    }

    filtered.forEach(student => {
        const row = document.createElement("tr");

        addCell(row, student.id);
        addCell(row, student.name);

        addCell(row, "••••••••••");
        addCell(row, "••••••••••••");

        const statusCell = document.createElement("td");
        const status = document.createElement("span");

        status.className = student.encrypted === true ? "student-status" : "badge neutral";
        status.textContent = student.encrypted === true ? "Đã mã hóa" : "Chưa xác định";

        statusCell.appendChild(status);
        row.appendChild(statusCell);

        const actionCell = document.createElement("td");

        if (userRole === "admin") {

            // NUT GIAI MA
            const decryptButton = document.createElement("button");
            decryptButton.className = "btn btn-light";
            decryptButton.textContent = "Giải mã";
            decryptButton.style.marginRight = "8px";

            decryptButton.addEventListener("click", () => {
                showDecryptedStudent(
                    student.id,
                    decryptButton
                );
            });

            actionCell.appendChild(decryptButton);

            // NUT XOA
            const deleteButton = document.createElement("button");
            deleteButton.className = "btn-danger";
            deleteButton.textContent = "Xóa";

            deleteButton.addEventListener("click", () => {
                deleteStudent(student.id, deleteButton);
            });

            actionCell.appendChild(deleteButton);

        } else {
            actionCell.textContent = "Chỉ xem";
        }

        row.appendChild(actionCell);
        tableBody.appendChild(row);
    });

    totalStudents.textContent = students.length;

    encryptedStudents.textContent = students.filter(
        student => student.encrypted
    ).length;
}


// ========================================
// GIAI MA DU LIEU - CHI ADMIN
// ========================================

async function showDecryptedStudent(studentId, button) {
    if (userRole !== "admin") {
        UI.toast("Bạn không có quyền giải mã.", "error");
        return;
    }

    if (!await UI.confirm({title:"Giải mã hồ sơ", message:"Hiển thị tạm thời thông tin nhạy cảm của hồ sơ " + studentId + ". Yêu cầu giải mã được ghi vào Audit Log.", label:"Xác nhận giải mã"})) return;
    closeDecryptModal();
    const requestVersion = decryptRequestVersion;

    UI.busy(button, true);
    button.textContent = "Đang giải mã...";

    try {
        const data = await api(
            "/api/students/" +
            encodeURIComponent(studentId) +
            "/decrypt",
            {
                method: "POST",
                cache: "no-store",
                headers: {
                    "X-CSRF-Token": csrfToken
                }
            }
        );

        // Ignore a response if the tab was hidden or a newer close/request occurred.
        if (document.hidden || requestVersion !== decryptRequestVersion) return;
        // Chi hien thi khi nguoi dung yeu cau
        decryptedId.textContent = data.id;
        decryptedPhone.textContent = data.phone;
        decryptedAddress.textContent = data.address;

        decryptModal.hidden = false;

        // Tu dong an thong tin sau 60 giay
        decryptTimer = setTimeout(() => {
            closeDecryptModal();
        }, 60000);

    } catch (error) {
        UI.toast(
            "Không thể giải mã hồ sơ:\n" +
            error.message, "error"
        );

    } finally {
        UI.busy(button, false);
        button.textContent = "Giải mã";
    }
}


// ========================================
// DONG VA XOA DU LIEU KHOI GIAO DIEN
// ========================================

function closeDecryptModal() {
    decryptRequestVersion++;
    if (decryptTimer !== null) {
        clearTimeout(decryptTimer);
        decryptTimer = null;
    }

    decryptModal.hidden = true;

    // Khong giu ban ro trong DOM sau khi dong
    decryptedId.textContent = "";
    decryptedPhone.textContent = "";
    decryptedAddress.textContent = "";
}


document.getElementById("closeDecryptModal")
    .addEventListener("click", closeDecryptModal);

document.getElementById("hideDecryptedBtn")
    .addEventListener("click", closeDecryptModal);

decryptModal.addEventListener("click", event => {
    if (event.target === decryptModal) {
        closeDecryptModal();
    }
});

document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
        closeDecryptModal();
    }
});


// ========================================
// MO / DONG FORM THEM HO SO
// ========================================

function openModal() {
    if (userRole !== "admin") {
        return;
    }

    modal.hidden = false;
}


function closeModal() {
    modal.hidden = true;
    form.reset();
}


document.getElementById("openAddModal")
    .addEventListener("click", openModal);

document.getElementById("closeModal")
    .addEventListener("click", closeModal);

document.getElementById("cancelModal")
    .addEventListener("click", closeModal);

modal.addEventListener("click", event => {
    if (event.target === modal) {
        closeModal();
    }
});

document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
        if (!modal.hidden) {
            closeModal();
        }

        if (!decryptModal.hidden) {
            closeDecryptModal();
        }
    }
});


// ========================================
// THEM SINH VIEN - ADMIN
// ========================================

form.addEventListener("submit", async event => {
    event.preventDefault();
    if (saveButton.disabled) return;

    if (userRole !== "admin") {
        UI.toast("Bạn không có quyền thêm hồ sơ.", "error");
        return;
    }

    const student = {
        id: document.getElementById("studentId").value.trim(),
        name: document.getElementById("studentName").value.trim(),
        phone: document.getElementById("studentPhone").value.trim(),
        address: document.getElementById("studentAddress").value.trim()
    };

    UI.busy(saveButton, true);
    saveButton.textContent = "Đang mã hóa và lưu...";

    try {
        await api("/api/students", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfToken
            },
            body: JSON.stringify(student)
        });

        closeModal();
        await loadStudents();

        UI.toast("Đã mã hóa và lưu hồ sơ thành công!", "success");

    } catch (error) {
        UI.toast("Lỗi thêm hồ sơ:\n" + error.message, "error");

    } finally {
        UI.busy(saveButton, false);
        saveButton.textContent = "Mã hóa và lưu hồ sơ";
    }
});


// ========================================
// XOA SINH VIEN - ADMIN
// ========================================

async function deleteStudent(studentId, button) {
    if (userRole !== "admin") {
        return;
    }

    if (!await UI.confirm({title:"Xóa hồ sơ sinh viên?", message:"Hồ sơ " + studentId + " sẽ bị xóa. Thao tác này không thể hoàn tác.", label:"Xóa hồ sơ", danger:true})) {
        return;
    }

    UI.busy(button, true);
    try {
        await api(
            "/api/students/" + encodeURIComponent(studentId),
            {
                method: "DELETE",
                headers: {
                    "X-CSRF-Token": csrfToken
                }
            }
        );

        await loadStudents();
        UI.toast("Đã xóa hồ sơ " + studentId + ".", "success");

    } catch (error) {
        UI.toast("Không thể xóa:\n" + error.message, "error");
    } finally {
        UI.busy(button, false);
    }
}


// ========================================
// IMPORT EXCEL - ADMIN
// ========================================

importButton.addEventListener("click", () => {
    if (userRole === "admin") {
        excelFile.click();
    }
});


excelFile.addEventListener("change", async () => {
    if (userRole !== "admin") {
        return;
    }

    const file = excelFile.files[0];

    if (!file) {
        return;
    }

    if (!file.name.toLowerCase().endsWith(".xlsx")) {
        UI.toast("Vui lòng chọn file Excel .xlsx.", "error");
        excelFile.value = "";
        return;
    }

    if (file.size > 5 * 1024 * 1024) {
        UI.toast("File vượt quá 5 MB.", "error");
        excelFile.value = "";
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    UI.busy(importButton, true);
    importButton.textContent = "Đang mã hóa...";

    try {
        const result = await api("/api/import-excel", {
            method: "POST",
            headers: {
                "X-CSRF-Token": csrfToken
            },
            body: formData
        });

        await loadStudents();

        let message =
            "KẾT QUẢ NHẬP EXCEL\n\n" +
            "Đã mã hóa và lưu: " + result.added + "\n" +
            "Trùng MSSV: " + result.duplicates + "\n" +
            "Không hợp lệ: " + result.invalid + "\n" +
            "Tổng hồ sơ: " + result.total;

        if (result.errors.length) {
            message += "\n\n" + result.errors.join("\n");
        }

        if (result.limited) {
            message += "\n\nĐã đạt giới hạn 1.000 dòng.";
        }

        UI.toast(message, "success");

    } catch (error) {
        UI.toast("Import thất bại:\n" + error.message, "error");

    } finally {
        excelFile.value = "";
        UI.busy(importButton, false);
        importButton.textContent = "↑ Nhập Excel";
    }
});


// ========================================
// TIM KIEM
// ========================================

searchInput.addEventListener("input", renderStudents);
document.getElementById("reloadStudentsBtn").addEventListener("click", async event => {
    const button = event.currentTarget;
    UI.busy(button, true);
    try { await loadStudents(); } finally { UI.busy(button, false); }
});


// ========================================
// KHOI DONG
// ========================================

initialize();
