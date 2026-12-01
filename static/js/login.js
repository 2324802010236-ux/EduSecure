'use strict';
const loginForm = document.getElementById('loginForm');
const loginButton = document.getElementById('loginButton');
const errorMessage = document.getElementById('errorMessage');
const buttonLabel = loginButton.querySelector('span');
loginForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (loginButton.disabled) return;
    errorMessage.hidden = true;
    UI.busy(loginButton, true); buttonLabel.textContent = 'Đang xác thực…';
    try {
        const response = await fetch('/api/auth/login', {
            method:'POST', credentials:'same-origin', cache:'no-store',
            headers:{'Content-Type':'application/json'},
            body:JSON.stringify({username:document.getElementById('username').value.trim(), password:document.getElementById('password').value})
        });
        const result = await response.json();
        if (!response.ok) throw new Error(response.status === 429 ? 'Đăng nhập tạm khóa 15 phút. Vui lòng thử lại sau.' : typeof result.detail === 'string' ? result.detail : 'Đăng nhập thất bại. Vui lòng thử lại.');
        // Preserve the pending-session flow; OTP validation remains on the backend.
        window.location.replace(result.requires_2fa === true ? '/2fa' : '/');
    } catch (error) {
        errorMessage.textContent = error instanceof TypeError ? 'Không thể kết nối máy chủ. Vui lòng kiểm tra kết nối và thử lại.' : error.message;
        errorMessage.hidden = false;
    } finally {
        UI.busy(loginButton, false); buttonLabel.textContent = 'Đăng nhập';
    }
});
