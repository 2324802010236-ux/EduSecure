'use strict';
let csrfToken = "";
async function initializePage() {
    try {
        const response = await fetch("/api/auth/me", { credentials: "same-origin", cache: "no-store" });
        if (response.status === 401) { window.location.replace("/"); return; }
        if (!response.ok) throw new Error("Không xác thực được tài khoản.");
        const user = await response.json();
        if (user.role !== "admin") {
            showError("Tài khoản Viewer không có quyền quản lý khóa.");
            return;
        }
        csrfToken = user.csrf_token;
        UI.session(user);
        await loadKeyStatus();
    } catch (error) { showError(error.message); }
}
async function loadKeyStatus() {
    const refreshButton = document.getElementById("refreshBtn");
    UI.busy(refreshButton, true);
    refreshButton.textContent = "Đang tải...";
    document.getElementById("vaultStatus").textContent = "Đang kiểm tra";
    document.getElementById("vaultStatus").dataset.state = "checking";
    try {
        const response = await fetch("/api/keys/status", { credentials: "same-origin", cache: "no-store" });
        if (response.status === 401) { window.location.replace("/"); return; }
        const data = await response.json();
        if (!response.ok) {
            throw new Error(typeof data.detail === "string" ? data.detail : "Không tải được thông tin khóa.");
        }
        document.getElementById("vaultStatus").textContent = data.vault_connected ? "Đã kết nối" : "Mất kết nối";
        document.getElementById("vaultStatus").dataset.state = data.vault_connected ? "online" : "offline";
        document.getElementById("latestVersion").textContent = "Version " + data.latest_version;
        document.getElementById("totalStudents").textContent = data.total_students;
        document.getElementById("keyName").textContent = data.key_name;
        document.getElementById("keyType").textContent = data.key_type;
        document.getElementById("keyLatest").textContent = "Version " + data.latest_version;
        document.getElementById("minimumVersion").textContent = "Version " + data.minimum_decryption_version;
        renderVersionChart(data.wrapped_dek_versions, data.total_students);
        const message = document.getElementById("keyMessage");
        message.className = "key-message";
        message.textContent = "Đã cập nhật từ Vault và PostgreSQL lúc " + new Date().toLocaleTimeString("vi-VN") + ".";
    } catch (error) {
        document.getElementById("vaultStatus").textContent = "Không khả dụng";
        document.getElementById("vaultStatus").dataset.state = "offline";
        ["latestVersion", "totalStudents", "keyName", "keyType", "keyLatest", "minimumVersion"].forEach(id => { document.getElementById(id).textContent = "—"; });
        document.getElementById("versionChart").textContent = "Không tải được thống kê phiên bản. Vui lòng thử lại.";
        showError(error.message);
    } finally {
        UI.busy(refreshButton, false);
        refreshButton.textContent = "Làm mới dữ liệu";
    }
}
function renderVersionChart(versions, total) {
    const chart = document.getElementById("versionChart");
    chart.replaceChildren();
    if (!versions.length) { chart.textContent = "Chưa có phiên bản khóa."; return; }
    versions.forEach(item => {
        const percentage = total > 0 ? Math.round(item.count * 100 / total) : 0;
        const row = document.createElement("div");
        row.className = "version-row";
        const title = document.createElement("strong");
        title.textContent = "Version " + item.version;
        const track = document.createElement("div");
        track.className = "version-track";
        const fill = document.createElement("div");
        fill.className = "version-fill";
        fill.style.width = percentage + "%";
        track.appendChild(fill);
        const count = document.createElement("span");
        count.className = "version-count";
        count.textContent = item.count + " hồ sơ";
        row.appendChild(title);
        row.appendChild(track);
        row.appendChild(count);
        chart.appendChild(row);
    });
}
function showError(message) {
    const element = document.getElementById("keyMessage");
    element.className = "key-message error";
    element.textContent = message;
    UI.toast(message, "error");
}
document.getElementById("refreshBtn").addEventListener("click", loadKeyStatus);
document.getElementById("logoutBtn").addEventListener("click", async () => {
    try {
        const response = await fetch("/api/auth/logout", {
            method: "POST", credentials: "same-origin", headers: { "X-CSRF-Token": csrfToken }
        });
        if (!response.ok) throw new Error("Không thể đăng xuất.");
        window.location.replace("/");
    } catch (error) { showError(error.message); }
});
initializePage();
