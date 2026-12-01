/* Shared presentation helpers. API credentials and secrets stay in page memory. */
'use strict';
window.UI = (() => {
    const $ = id => document.getElementById(id);
    function toast(message, type = 'info') {
        let region = $('toastRegion');
        if (!region) {
            region = document.createElement('div');
            region.id = 'toastRegion';
            region.className = 'toast-region';
            region.setAttribute('aria-live', 'polite');
            document.body.append(region);
        }
        const item = document.createElement('div');
        item.className = 'toast ' + type;
        const mark = document.createElement('span');
        mark.className = 'toast-mark';
        mark.textContent = type === 'error' ? '!' : type === 'success' ? '✓' : 'i';
        const text = document.createElement('span');
        text.textContent = message;
        const close = document.createElement('button');
        close.type = 'button'; close.textContent = '×'; close.setAttribute('aria-label', 'Đóng thông báo');
        const dismiss = () => { item.classList.add('leaving'); setTimeout(() => item.remove(), 180); };
        close.addEventListener('click', dismiss);
        item.append(mark, text, close); region.append(item);
        setTimeout(dismiss, type === 'error' ? 10000 : 6000);
    }
    function confirm({title = 'Xác nhận thao tác', message = '', typed = null, label = 'Xác nhận', danger = false} = {}) {
        return new Promise(resolve => {
            const previous = document.activeElement;
            const dialog = document.createElement('dialog'); dialog.className = 'confirm-dialog';
            const heading = document.createElement('h2'); heading.id = 'confirmTitle'; heading.textContent = title;
            dialog.setAttribute('aria-labelledby', heading.id);
            const description = document.createElement('p'); description.textContent = message; description.id = 'confirmDescription';
            dialog.setAttribute('aria-describedby', description.id);
            const form = document.createElement('form');
            dialog.append(heading, description, form);
            let input;
            if (typed !== null) {
                const field = document.createElement('label'); field.textContent = 'Nhập chính xác tên tài khoản: ' + typed; field.htmlFor = 'confirmTyped';
                input = document.createElement('input'); input.id = 'confirmTyped'; input.autocomplete = 'off'; input.spellcheck = false; input.required = true;
                form.append(field, input);
            }
            const actions = document.createElement('div'); actions.className = 'form-actions';
            const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'btn btn-light'; cancel.textContent = 'Hủy';
            const accept = document.createElement('button'); accept.type = 'submit'; accept.className = 'btn ' + (danger ? 'btn-danger-solid' : 'btn-primary'); accept.textContent = label;
            accept.disabled = typed !== null;
            input?.addEventListener('input', () => { accept.disabled = input.value.trim() !== typed; });
            let settled = false;
            const finish = value => {
                if (settled) return;
                settled = true;
                dialog.classList.add('closing');
                setTimeout(() => { dialog.close(); dialog.remove(); previous?.focus(); resolve(value); }, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 160);
            };
            cancel.addEventListener('click', () => finish(false));
            dialog.addEventListener('cancel', event => { event.preventDefault(); finish(false); });
            dialog.addEventListener('click', event => { if (event.target === dialog) { const rect = dialog.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) finish(false); } });
            form.addEventListener('submit', event => { event.preventDefault(); if (typed === null || input.value.trim() === typed) finish(true); });
            actions.append(cancel, accept); form.append(actions); document.body.append(dialog); dialog.showModal();
            (input || cancel).focus();
        });
    }
    function tableState(body, columns, text, state = 'empty') {
        body.replaceChildren();
        if (state === 'loading') {
            for (let i = 0; i < 4; i++) {
                const row = document.createElement('tr'); row.setAttribute('aria-hidden', 'true');
                for (let j = 0; j < columns; j++) { const td = document.createElement('td'); const line = document.createElement('span'); line.className = 'skeleton'; td.append(line); row.append(td); }
                body.append(row);
            }
        }
        const row = document.createElement('tr'), td = document.createElement('td');
        td.colSpan = columns; td.className = 'empty ' + (state === 'error' ? 'error-text' : ''); td.textContent = text;
        row.append(td); body.append(row); body.setAttribute('aria-busy', String(state === 'loading'));
    }
    function busy(button, value) { button.disabled = value; button.setAttribute('aria-busy', String(value)); }
    function session(user) {
        $('currentUser').textContent = user.username + ' | ' + (user.role === 'admin' ? 'Quản trị viên' : 'Người xem');
        document.querySelectorAll('[data-admin-nav]').forEach(link => { link.hidden = user.role !== 'admin'; });
    }
    function passwordStrength() {
        const input = $('password'), meter = $('passwordStrength');
        if (!input || !meter) return;
        const value = input.value;
        const kinds = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^a-zA-Z0-9]/].filter(test => test.test(value)).length;
        const score = !value ? 0 : value.length < 12 ? 1 : kinds < 3 ? 2 : value.length < 16 ? 3 : 4;
        meter.value = score;
        $('strengthLabel').textContent = ['Chưa nhập mật khẩu', 'Yếu · cần ít nhất 12 ký tự', 'Trung bình · thêm chữ, số và ký hiệu', 'Khá · nên dùng ít nhất 16 ký tự', 'Mạnh · độ dài và độ đa dạng tốt'][score];
    }
    function init() {
        const sidebar = $('sidebar'), toggle = $('menuToggle'), backdrop = $('sidebarBackdrop');
        const viewport = matchMedia('(max-width: 900px)');
        const sidebarPreference = 'edusecure.sidebarCollapsed';
        let desktopCollapsed = false;
        try { desktopCollapsed = localStorage.getItem(sidebarPreference) === 'true'; } catch { /* Storage may be disabled. */ }
        const renderSidebar = () => {
            if (!sidebar || !toggle) return;
            const mobileOpen = viewport.matches && document.body.classList.contains('nav-open');
            const visible = viewport.matches ? mobileOpen : !desktopCollapsed;
            document.body.classList.toggle('sidebar-collapsed', !viewport.matches && desktopCollapsed);
            sidebar.inert = !visible;
            if ($('mainContent')) $('mainContent').inert = mobileOpen;
            if (backdrop) backdrop.hidden = !mobileOpen;
            toggle.setAttribute('aria-expanded', String(visible));
            toggle.setAttribute('aria-label', visible ? 'Ẩn menu' : 'Hiện menu');
            toggle.title = visible ? 'Ẩn menu' : 'Hiện menu';
        };
        const setMenu = open => {
            document.body.classList.toggle('nav-open', viewport.matches && open);
            renderSidebar();
            if (viewport.matches && open) sidebar?.querySelector('a')?.focus();
            else toggle?.focus();
        };
        toggle?.addEventListener('click', () => {
            if (viewport.matches) { setMenu(!document.body.classList.contains('nav-open')); return; }
            desktopCollapsed = !desktopCollapsed;
            try { localStorage.setItem(sidebarPreference, String(desktopCollapsed)); } catch { /* Toggling still works without storage. */ }
            renderSidebar();
        });
        backdrop?.addEventListener('click', () => setMenu(false));
        sidebar?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => { if (window.innerWidth <= 900) setMenu(false); }));
        const resize = () => {
            document.body.classList.remove('nav-open');
            renderSidebar();
            if (sidebar?.inert && sidebar.contains(document.activeElement)) toggle?.focus();
        };
        viewport.addEventListener('change', resize); resize();
        document.querySelectorAll('input[type="password"]').forEach(input => {
            const wrap = document.createElement('div'); wrap.className = 'password-wrap'; input.before(wrap); wrap.append(input);
            const button = document.createElement('button'); button.type = 'button'; button.className = 'password-toggle'; button.textContent = 'Hiện'; button.setAttribute('aria-label', 'Hiện mật khẩu'); button.setAttribute('aria-controls', input.id); button.setAttribute('aria-pressed', 'false');
            button.addEventListener('click', () => { const show = input.type === 'password'; input.type = show ? 'text' : 'password'; button.textContent = show ? 'Ẩn' : 'Hiện'; button.setAttribute('aria-label', show ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'); button.setAttribute('aria-pressed', String(show)); });
            wrap.append(button);
        });
        $('password')?.addEventListener('input', passwordStrength);
        $('viewerForm')?.addEventListener('reset', () => setTimeout(passwordStrength, 0));
        // Existing overlays keep their own close callbacks, including plaintext cleanup.
        let previousFocus = null, activeOverlay = null;
        const observeOverlay = overlay => {
            const observer = new MutationObserver(() => {
                if (!overlay.hidden) { previousFocus = document.activeElement; activeOverlay = overlay; document.body.classList.add('modal-open'); document.querySelector('.layout')?.setAttribute('inert', ''); (overlay.querySelector('input') || overlay.querySelector('button'))?.focus(); }
                else if (activeOverlay === overlay) { activeOverlay = null; document.body.classList.remove('modal-open'); document.querySelector('.layout')?.removeAttribute('inert'); previousFocus?.focus(); }
            });
            observer.observe(overlay, {attributes:true, attributeFilter:['hidden']});
        };
        document.querySelectorAll('.modal-overlay').forEach(observeOverlay);
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && document.body.classList.contains('nav-open')) setMenu(false);
            const scope = activeOverlay || (document.body.classList.contains('nav-open') ? sidebar : null);
            if (!scope) return;
            if (event.key === 'Escape') scope.querySelector('.close-btn')?.click();
            if (event.key === 'Tab') {
                const elements = [...scope.querySelectorAll('a,button,input,select,[tabindex="0"]')].filter(el => !el.disabled && el.getClientRects().length);
                const first = elements[0], last = elements[elements.length - 1];
                if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
                else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
            }
        });
        document.querySelectorAll('.stat-card strong,.key-card strong,.security-card strong,.alert-card strong').forEach(el => {
            new MutationObserver(() => { el.classList.remove('stat-updated'); requestAnimationFrame(() => el.classList.add('stat-updated')); }).observe(el, {childList:true, characterData:true, subtree:true});
        });
        document.querySelectorAll('input[type="search"]').forEach(el => { if (!el.labels?.length) el.setAttribute('aria-label', el.placeholder || 'Tìm kiếm'); });
        document.querySelectorAll('.table-container,.security-table-wrap,.alert-table-container,.account-table-container').forEach(el => { el.tabIndex = 0; el.setAttribute('role', 'region'); el.setAttribute('aria-label', 'Bảng dữ liệu, có thể cuộn ngang để xem đủ các cột và thao tác'); });
        document.querySelectorAll('[id$="Rows"],#studentTableBody').forEach(el => new MutationObserver(() => { if (!el.querySelector('.skeleton')) el.setAttribute('aria-busy', 'false'); }).observe(el, {childList:true}));
    }
    document.addEventListener('DOMContentLoaded', init);
    return {toast, confirm, tableState, busy, session, passwordStrength};
})();
