let csrfToken = "";
let allAlerts = [];
let alertsLoaded = false;

const LABELS = {
    LOGIN_FAILED: "Đăng nhập sai",
    ACCESS_DENIED: "Truy cập bị từ chối",
    LOGIN_LOCK: "Khóa đăng nhập",
    MFA_FAILED: "OTP không hợp lệ",
    MFA_LOCK: "Khóa xác thực OTP"
};


// Phan loai su kien Audit Log
function classify(log) {
    if (log.action === "LOGIN" &&
        log.outcome === "FAILED") {
        return "LOGIN_FAILED";
    }

    if (log.action === "ACCESS_DENIED") {
        return "ACCESS_DENIED";
    }

    if (log.action === "LOGIN_LOCK") {
        return "LOGIN_LOCK";
    }

    if (log.action === "MFA_VERIFY" &&
        log.outcome === "FAILED") {
        return "MFA_FAILED";
    }

    if (log.action === "MFA_LOCK") {
        return "MFA_LOCK";
    }

    return null;
}


// Hien thi thong bao
function showMessage(message, isError = false) {
    const element = document.getElementById("message");
    element.textContent = message;
    element.className = isError
        ? "alert-message error"
        : "alert-message";
    if (isError) UI.toast(message, "error");
}


// Chuyen doi thoi gian sang gio Viet Nam
function formatTime(value) {
    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "—";
    }

    return date.toLocaleString("vi-VN", {
        timeZone: "Asia/Ho_Chi_Minh"
    });
}


// Tao o trong bang an toan
function addCell(row, value) {
    const cell = document.createElement("td");
    cell.textContent = value == null ? "—" : String(value);
    row.appendChild(cell);
    return cell;
}


// Cap nhat thong ke
function updateStats() {
    const counts = {
        LOGIN_FAILED: 0,
        ACCESS_DENIED: 0,
        LOGIN_LOCK: 0,
        MFA_FAILED: 0,
        MFA_LOCK: 0
    };

    allAlerts.forEach(log => {
        counts[log.category]++;
    });

    document.getElementById("totalAlerts").textContent =
        allAlerts.length;

    document.getElementById("loginFailed").textContent =
        counts.LOGIN_FAILED;

    document.getElementById("accessDenied").textContent =
        counts.ACCESS_DENIED;

    document.getElementById("loginLocked").textContent =
        counts.LOGIN_LOCK;

    document.getElementById("mfaFailed").textContent =
        counts.MFA_FAILED;

    document.getElementById("mfaLocked").textContent =
        counts.MFA_LOCK;
    renderDistribution(counts);
}

function renderDistribution(counts) {
    const chart = document.getElementById("alertDistribution");
    chart.replaceChildren();
    chart.setAttribute("aria-label", Object.entries(counts).map(([key,count]) => LABELS[key] + ": " + count).join("; ") + ". Trong tối đa 100 nhật ký gần nhất.");
    for (const [category, count] of Object.entries(counts)) {
        const item = document.createElement("div"); item.className = "distribution-item";
        const label = document.createElement("div"); label.className = "distribution-label";
        const name = document.createElement("span"); name.textContent = LABELS[category];
        const value = document.createElement("strong"); value.textContent = count;
        const track = document.createElement("div"); track.className = "version-track";
        const fill = document.createElement("div"); fill.className = "version-fill";
        fill.style.width = (allAlerts.length ? count * 100 / allAlerts.length : 0) + "%";
        label.append(name, value); track.append(fill); item.append(label, track); chart.append(item);
    }
}


// Hien thi bang canh bao
function renderTable() {
    if (!alertsLoaded) return;
    const category =
        document.getElementById("categoryFilter").value;

    const keyword =
        document.getElementById("searchInput")
        .value.trim().toLowerCase();

    const filtered = allAlerts.filter(log => {
        if (category !== "ALL" &&
            log.category !== category) {
            return false;
        }

        const searchable = [
            log.username,
            log.action,
            log.reason_code,
            LABELS[log.category]
        ].join(" ").toLowerCase();

        return searchable.includes(keyword);
    });

    const body = document.getElementById("alertRows");
    body.replaceChildren();

    if (!filtered.length) {
        const row = document.createElement("tr");
        const cell = addCell(
            row,
            "Không có cảnh báo phù hợp."
        );
        cell.colSpan = 6;
        body.appendChild(row);
    }

    filtered.forEach(log => {
        const row = document.createElement("tr");

        addCell(row, formatTime(log.created_at));
        addCell(row, log.username);
        addCell(row, LABELS[log.category]);
        addCell(row, log.action);

        const resultCell = document.createElement("td");
        const tag = document.createElement("span");

        tag.className = "alert-tag " + log.outcome;
        tag.textContent = log.outcome;

        resultCell.appendChild(tag);
        row.appendChild(resultCell);

        addCell(row, log.reason_code);
        body.appendChild(row);
    });

    document.getElementById("countMessage").textContent =
        "Đang hiển thị " + filtered.length +
        "/" + allAlerts.length + " cảnh báo.";
}


// Lay du lieu truc tiep tu API Audit Log
async function loadAlerts() {
    const button = document.getElementById("refreshBtn");
    UI.busy(button, true);
    UI.tableState(document.getElementById("alertRows"), 6, "Đang tải cảnh báo…", "loading");

    try {
        const response = await fetch("/api/audit-logs", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error(
                "Không tải được Audit Log (HTTP " +
                response.status + ")."
            );
        }

        const data = await response.json();

        if (!Array.isArray(data.logs)) {
            throw new Error(
                "Định dạng dữ liệu Audit Log không hợp lệ."
            );
        }

        allAlerts = data.logs
            .map(log => ({
                ...log,
                category: classify(log)
            }))
            .filter(log => log.category !== null);

        alertsLoaded = true;
        updateStats();
        renderTable();

        showMessage(
            "Đã cập nhật cảnh báo từ PostgreSQL. " +
            "Đã đọc " + data.logs.length +
            " nhật ký gần nhất."
        );

    } catch (error) {
        allAlerts = [];
        alertsLoaded = false;
        ["totalAlerts","loginFailed","accessDenied","loginLocked","mfaFailed","mfaLocked"].forEach(id => { document.getElementById(id).textContent = "—"; });
        UI.tableState(document.getElementById("alertRows"), 6, "Không tải được cảnh báo. Vui lòng làm mới để thử lại.", "error");
        document.getElementById("alertDistribution").textContent = "Không tải được dữ liệu phân bố.";
        document.getElementById("alertDistribution").setAttribute("aria-label", "Không tải được dữ liệu phân bố.");
        document.getElementById("countMessage").textContent = "Chưa tải được dữ liệu.";
        showMessage(error.message, true);

    } finally {
        UI.busy(button, false);
    }
}


// Kiem tra Admin
async function initializePage() {
    try {
        const response = await fetch("/api/auth/me", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Phiên đăng nhập không hợp lệ.");
        }

        const user = await response.json();

        if (user.role !== "admin") {
            throw new Error("Bạn không có quyền quản trị.");
        }

        csrfToken = user.csrf_token;

        UI.session(user);

        await loadAlerts();

    } catch (error) {
        showMessage(error.message, true);
        UI.tableState(document.getElementById("alertRows"), 6, "Không thể xác thực quyền truy cập.", "error");
    }
}


// Su kien giao dien
document.getElementById("refreshBtn")
    .addEventListener("click", loadAlerts);

document.getElementById("categoryFilter")
    .addEventListener("change", renderTable);

document.getElementById("searchInput")
    .addEventListener("input", renderTable);


// Dang xuat
document.getElementById("logoutBtn")
    .addEventListener("click", async () => {
        try {
        const response = await fetch("/api/auth/logout", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "X-CSRF-Token": csrfToken
            }
        });

        if (response.ok) {
            window.location.replace("/");
        } else {
            showMessage("Không thể đăng xuất.", true);
        }
        } catch (error) { showMessage("Không thể kết nối máy chủ để đăng xuất.", true); }
    });

initializePage();
