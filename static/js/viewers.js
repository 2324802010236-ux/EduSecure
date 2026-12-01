// ============================================
// BIEN HE THONG
// ============================================

let csrfToken = "";
let isAdmin = false;

const form = document.getElementById("viewerForm");
const message = document.getElementById("message");


// ============================================
// THONG BAO
// ============================================

function showMessage(text, type = "", notify = true) {
    message.textContent = text;
    message.className = "account-message " + type;
    message.setAttribute("role", type === "error" ? "alert" : "status");
    if (notify) UI.toast(text, type || "info");
}


// ============================================
// GOI API
// ============================================

async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
        credentials: "same-origin",
        cache: "no-store",
        ...options
    });

    let data = {};

    try {
        data = await response.json();
    } catch {
        // Phan hoi khong co JSON
    }

    if (!response.ok) {
        let detail = data.detail;

        if (Array.isArray(detail)) {
            detail = detail.map(
                item => item.msg || "Du lieu khong hop le"
            ).join("; ");
        }

        if (typeof detail !== "string") {
            detail = "Yêu cầu thất bại.";
        }

        throw new Error(
            detail + " (HTTP " + response.status + ")"
        );
    }

    return data;
}


// ============================================
// KIEM TRA ADMIN
// ============================================

async function initialize() {
    try {
        const user = await apiRequest(
            "/api/auth/me"
        );

        if (user.role !== "admin") {
            throw new Error(
                "Chỉ Admin được quản lý tài khoản Viewer."
            );
        }

        isAdmin = true;
        csrfToken = user.csrf_token;

        UI.session(user);

        await loadViewers();

        showMessage(
            "Đã xác thực quyền quản trị.",
            "success", false
        );

    } catch (error) {
        isAdmin = false;
        showMessage(error.message, "error");
        UI.tableState(document.getElementById("viewerRows"), 4, error.message, "error");

        form.querySelectorAll(
            "input, button"
        ).forEach(element => {
            element.disabled = true;
        });

        document.getElementById(
            "refreshBtn"
        ).disabled = true;
    }
}


// ============================================
// DANH SACH VIEWER
// ============================================

async function loadViewers() {
    if (!isAdmin) return;
    const body = document.getElementById("viewerRows");
    UI.tableState(body, 4, "Đang tải danh sách tài khoản…", "loading");
    let data;
    try {
        data = await apiRequest("/api/viewers");
        if (!Array.isArray(data.accounts)) throw new Error("Danh sách tài khoản không hợp lệ.");
    } catch (error) {
        document.getElementById("viewerCount").textContent = "—";
        UI.tableState(body, 4, error.message, "error");
        throw error;
    }

    document.getElementById(
        "viewerCount"
    ).textContent = data.total;

    body.replaceChildren();

    if (data.accounts.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 4;
        cell.textContent =
            "Chưa có tài khoản Viewer.";

        row.appendChild(cell);
        body.appendChild(row);
        return;
    }

    data.accounts.forEach(account => {
        const row = document.createElement("tr");

        // TEN DANG NHAP
        const usernameCell = document.createElement("td");
        usernameCell.textContent = account.username;

        // VAI TRO
        const roleCell = document.createElement("td");
        roleCell.textContent = "Viewer";

        // TRANG THAI
        const statusCell = document.createElement("td");
        const statusBadge = document.createElement("span");

        statusBadge.className = account.is_active
            ? "account-status"
            : "account-status disabled";

        statusBadge.textContent = account.is_active
            ? "Hoạt động"
            : "Đã khóa";

        statusCell.appendChild(statusBadge);

        // HANH DONG
        const actionsCell = document.createElement("td");
        const actions = document.createElement("div");

        actions.className = "account-row-actions";

        // NUT KHOA / MO KHOA
        const statusButton = document.createElement("button");

        statusButton.type = "button";

        statusButton.className = account.is_active
            ? "account-btn lock"
            : "account-btn unlock";

        statusButton.textContent = account.is_active
            ? "🔒 Khóa"
            : "🔓 Mở khóa";

        statusButton.addEventListener(
            "click",
            () => changeStatus(
                account.username,
                account.is_active,
                statusButton
            )
        );

        // NUT XOA
        const deleteButton = document.createElement("button");

        deleteButton.type = "button";
        deleteButton.className = "account-btn delete";
        deleteButton.textContent = "🗑 Xóa";

        deleteButton.addEventListener(
            "click",
            () => deleteViewer(
                account.username,
                deleteButton
            )
        );

        actions.append(statusButton, deleteButton);
        actionsCell.appendChild(actions);

        row.append(
            usernameCell,
            roleCell,
            statusCell,
            actionsCell
        );

        body.appendChild(row);
    });
    filterViewers();
}

function filterViewers() {
    const query = document.getElementById("viewerSearch").value.trim().toLocaleLowerCase("vi-VN");
    const body = document.getElementById("viewerRows");
    body.querySelector(".filter-empty")?.remove();
    let visible = 0;
    body.querySelectorAll("tr").forEach(row => {
        if (row.children.length !== 4) return;
        row.hidden = !row.firstElementChild.textContent.toLocaleLowerCase("vi-VN").includes(query);
        if (!row.hidden) visible++;
    });
    if (!visible && body.querySelector("tr[hidden]")) {
        const row = document.createElement("tr"), cell = document.createElement("td");
        row.className = "filter-empty"; cell.colSpan = 4; cell.className = "empty"; cell.textContent = "Không có tài khoản phù hợp.";
        row.append(cell); body.append(row);
    }
}
document.getElementById("viewerSearch").addEventListener("input", filterViewers);


// ============================================
// KHOA / MO KHOA VIEWER
// ============================================

async function changeStatus(
    username,
    currentlyActive,
    button
) {
    if (!isAdmin) return;

    const newStatus = !currentlyActive;

    const action = newStatus
        ? "mở khóa"
        : "khóa";

    const confirmed = await UI.confirm({title:newStatus ? "Mở khóa tài khoản?" : "Khóa tài khoản?", message:"Bạn muốn " + action + " tài khoản " + username + "?", label:newStatus ? "Mở khóa" : "Khóa tài khoản", danger:!newStatus});

    if (!confirmed) return;

    UI.busy(button, true);

    try {
        await apiRequest(
            "/api/viewers/" +
            encodeURIComponent(username) +
            "/status",
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": csrfToken
                },
                body: JSON.stringify({
                    is_active: newStatus
                })
            }
        );

        await loadViewers();

        showMessage(
            "Đã " + action +
            " tài khoản " + username + ".",
            "success"
        );

    } catch (error) {
        UI.busy(button, false);
        showMessage(error.message, "error");
    }
}


// ============================================
// XOA TAI KHOAN VIEWER
// ============================================

async function deleteViewer(username, button) {
    if (!isAdmin) return;

    // Typed confirmation is mandatory before sending DELETE.
    if (!await UI.confirm({title:"Xóa tài khoản Viewer?", message:"Tài khoản " + username + " sẽ bị xóa vĩnh viễn. Nhật ký Audit Log vẫn được giữ.", typed:username, label:"Xóa tài khoản", danger:true})) return;
    UI.busy(button, true);

    try {
        await apiRequest(
            "/api/viewers/" +
            encodeURIComponent(username),
            {
                method: "DELETE",
                headers: {
                    "X-CSRF-Token": csrfToken
                }
            }
        );

        await loadViewers();

        showMessage(
            "Đã xóa tài khoản " + username +
            " khỏi hệ thống.",
            "success"
        );

    } catch (error) {
        UI.busy(button, false);
        showMessage(error.message, "error");
    }
}


// ============================================
// TAO MAT KHAU MANH
// ============================================

document.getElementById("generateBtn")
    .addEventListener("click", () => {

        const groups = ["abcdefghijkmnopqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789", "!@#$%_-"];
        // Rejection sampling avoids modulo bias; require each character group.
        const randomIndex = limit => {
            const range = 256 - (256 % limit);
            const random = new Uint8Array(1);
            do { crypto.getRandomValues(random); } while (random[0] >= range);
            return random[0] % limit;
        };
        const alphabet = groups.join("");
        const characters = groups.map(group => group[randomIndex(group.length)]);
        while (characters.length < 24) characters.push(alphabet[randomIndex(alphabet.length)]);
        for (let i = characters.length - 1; i > 0; i--) {
            const j = randomIndex(i + 1);
            [characters[i], characters[j]] = [characters[j], characters[i]];
        }
        const password = characters.join("");

        document.getElementById(
            "password"
        ).value = password;

        document.getElementById(
            "confirmPassword"
        ).value = password;
        UI.passwordStrength();

        showMessage(
            "Đã tạo mật khẩu. Hãy sao chép " +
            "và lưu an toàn trước khi cấp tài khoản."
        );
    });


// ============================================
// SAO CHEP MAT KHAU
// ============================================

document.getElementById("copyBtn")
    .addEventListener("click", async () => {

        const password = document.getElementById(
            "password"
        ).value;

        if (!password) {
            showMessage(
                "Chưa có mật khẩu để sao chép.",
                "error"
            );
            return;
        }

        try {
            await navigator.clipboard.writeText(password);

            showMessage(
                "Đã sao chép mật khẩu. " +
                "Hãy chia sẻ qua kênh an toàn."
            );

        } catch {
            showMessage(
                "Không thể sao chép mật khẩu.",
                "error"
            );
        }
    });


// ============================================
// TAO VIEWER MOI
// ============================================

form.addEventListener(
    "submit",
    async (event) => {
        event.preventDefault();

        if (!isAdmin) return;

        const username = document.getElementById(
            "username"
        ).value.trim();

        const password = document.getElementById(
            "password"
        ).value;

        const confirmPassword = document.getElementById(
            "confirmPassword"
        ).value;

        if (password !== confirmPassword) {
            showMessage(
                "Hai mật khẩu không khớp.",
                "error"
            );
            return;
        }

        const button = document.getElementById(
            "createBtn"
        );

        if (button.disabled) return;
        UI.busy(button, true);

        try {
            await apiRequest(
                "/api/viewers",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRF-Token": csrfToken
                    },
                    body: JSON.stringify({
                        username,
                        password
                    })
                }
            );

            form.reset();

            await loadViewers();

            showMessage(
                "Đã tạo thành công tài khoản " +
                username + " với quyền Viewer.",
                "success"
            );

        } catch (error) {
            showMessage(error.message, "error");

        } finally {
            UI.busy(button, false);
        }
    }
);


// ============================================
// LAM MOI DANH SACH
// ============================================

document.getElementById("refreshBtn")
    .addEventListener("click", async () => {
        const button = document.getElementById("refreshBtn");
        UI.busy(button, true);
        try {
            await loadViewers();

            showMessage(
                "Đã cập nhật danh sách tài khoản.",
                "success"
            );

        } catch (error) {
            showMessage(error.message, "error");
        } finally {
            UI.busy(button, false);
        }
    });


// ============================================
// DANG XUAT
// ============================================

document.getElementById("logoutBtn")
    .addEventListener("click", async () => {

        try {
            await apiRequest(
                "/api/auth/logout",
                {
                    method: "POST",
                    headers: {
                        "X-CSRF-Token": csrfToken
                    }
                }
            );

            window.location.replace("/");

        } catch (error) {
            showMessage(error.message, "error");
        }
    });


// ============================================
// KHOI DONG TRANG
// ============================================

initialize();
