/**
 * AI Audit Analyst – Frontend Application Logic
 */

// ------------------------------------------------------------------
// State
// ------------------------------------------------------------------
let sessionId = null;
let isLoading = false;

// ------------------------------------------------------------------
// DOM References
// ------------------------------------------------------------------
const chatContainer   = document.getElementById('chatContainer');
const messagesDiv     = document.getElementById('messages');
const welcomeScreen   = document.getElementById('welcomeScreen');
const messageInput    = document.getElementById('messageInput');
const sendBtn         = document.getElementById('sendBtn');
const charCount       = document.getElementById('charCount');
const showSqlToggle   = document.getElementById('showSqlToggle');
const sidebar         = document.getElementById('sidebar');

// ------------------------------------------------------------------
// Input Handling & SQL Toggle
// ------------------------------------------------------------------

// Initialize SQL toggle state
if (showSqlToggle.checked) {
    document.body.classList.add('show-sql-enabled');
}
showSqlToggle.addEventListener('change', (e) => {
    if (e.target.checked) {
        document.body.classList.add('show-sql-enabled');
    } else {
        document.body.classList.remove('show-sql-enabled');
    }
});

messageInput.addEventListener('input', () => {
    autoResize(messageInput);
    const len = messageInput.value.length;
    charCount.textContent = `${len} / 1000`;
    sendBtn.disabled = len === 0 || isLoading;
});

messageInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        if (!sendBtn.disabled) sendMessage();
    }
});

function autoResize(el) {
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 120) + 'px';
}

// ------------------------------------------------------------------
// Sidebar Toggle (mobile)
// ------------------------------------------------------------------
let backdrop = null;

function toggleSidebar() {
    sidebar.classList.toggle('open');
    if (sidebar.classList.contains('open')) {
        if (!backdrop) {
            backdrop = document.createElement('div');
            backdrop.className = 'sidebar-backdrop visible';
            backdrop.addEventListener('click', toggleSidebar);
            document.body.appendChild(backdrop);
        } else {
            backdrop.classList.add('visible');
        }
    } else if (backdrop) {
        backdrop.classList.remove('visible');
    }
}

// ------------------------------------------------------------------
// New Chat
// ------------------------------------------------------------------
function startNewChat() {
    sessionId = null;
    messagesDiv.innerHTML = '';
    welcomeScreen.style.display = '';
    messagesDiv.style.display = 'none';
    messageInput.value = '';
    messageInput.style.height = 'auto';
    charCount.textContent = '0 / 1000';
    sendBtn.disabled = true;
    messageInput.focus();
}

// ------------------------------------------------------------------
// Quick Query
// ------------------------------------------------------------------
function sendQuickQuery(text, autoSend = false) {
    messageInput.value = text;
    autoResize(messageInput);
    sendBtn.disabled = false;
    charCount.textContent = `${text.length} / 1000`;
    if (autoSend) {
        sendMessage();
    } else {
        messageInput.focus();
    }
    // Close sidebar on mobile
    if (sidebar.classList.contains('open')) toggleSidebar();
}

// ------------------------------------------------------------------
// Send Message
// ------------------------------------------------------------------
async function sendMessage() {
    const text = messageInput.value.trim();
    if (!text || isLoading) return;

    isLoading = true;
    sendBtn.disabled = true;

    // Hide welcome, show messages
    welcomeScreen.style.display = 'none';
    messagesDiv.style.display = 'flex';

    // Render user message
    appendMessage('user', text);

    // Clear input
    messageInput.value = '';
    messageInput.style.height = 'auto';
    charCount.textContent = '0 / 1000';

    // Show loading
    const loadingEl = appendLoading();

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: text,
                session_id: sessionId,
                show_sql: showSqlToggle.checked,
            }),
        });

        if (!response.ok) {
            throw new Error(`Server error: ${response.status}`);
        }

        const data = await response.json();
        sessionId = data.session_id;

        // Remove loading
        loadingEl.remove();

        // Render assistant message
        appendAssistantMessage(data);

    } catch (err) {
        loadingEl.remove();
        appendError(err.message);
    } finally {
        isLoading = false;
        sendBtn.disabled = messageInput.value.trim().length === 0;
        messageInput.focus();
    }
}

// ------------------------------------------------------------------
// Render Helpers
// ------------------------------------------------------------------

function appendMessage(role, text) {
    const msg = document.createElement('div');
    msg.className = `message ${role}`;

    const avatarLabel = role === 'user' ? 'You' : 'AI';
    const senderLabel = role === 'user' ? 'You' : 'Audit Analyst';

    msg.innerHTML = `
        <div class="message-avatar">${avatarLabel.charAt(0)}</div>
        <div class="message-content">
            <div class="message-sender">${senderLabel}</div>
            <div class="message-body">${escapeHtml(text)}</div>
        </div>
    `;

    messagesDiv.appendChild(msg);
    scrollToBottom();
    return msg;
}

function appendAssistantMessage(data) {
    const msg = document.createElement('div');
    msg.className = 'message assistant';

    let bodyHtml = renderMarkdown(data.answer);

    // SQL block
    let sqlHtml = '';
    if (data.sql) {
        const sqlId = 'sql-' + Date.now();
        sqlHtml = `
            <div class="sql-block">
                <div class="sql-block-header">
                    <span class="sql-block-label">
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="16 18 22 12 16 6"/>
                            <polyline points="8 6 2 12 8 18"/>
                        </svg>
                        SQL Query
                    </span>
                    <button class="sql-block-copy" onclick="copySQL('${sqlId}')">Copy</button>
                </div>
                <pre id="${sqlId}">${escapeHtml(data.sql)}</pre>
            </div>
        `;
    }

    // Data table
    let tableHtml = '';
    if (data.data_table && data.data_table.columns.length > 0) {
        tableHtml = renderDataTable(data.data_table);
    }

    msg.innerHTML = `
        <div class="message-avatar">A</div>
        <div class="message-content">
            <div class="message-sender">Audit Analyst</div>
            <div class="message-body">${bodyHtml}</div>
            ${sqlHtml}
            ${tableHtml}
        </div>
    `;

    messagesDiv.appendChild(msg);
    scrollToBottom();
}

function appendLoading() {
    const msg = document.createElement('div');
    msg.className = 'message assistant';
    msg.innerHTML = `
        <div class="message-avatar">A</div>
        <div class="message-content">
            <div class="message-sender">Audit Analyst</div>
            <div class="message-loading">
                <div class="loading-dots">
                    <div class="loading-dot"></div>
                    <div class="loading-dot"></div>
                    <div class="loading-dot"></div>
                </div>
                <span class="loading-text">Analyzing your question...</span>
            </div>
        </div>
    `;
    messagesDiv.appendChild(msg);
    scrollToBottom();
    return msg;
}

function appendError(message) {
    const msg = document.createElement('div');
    msg.className = 'message assistant';
    msg.innerHTML = `
        <div class="message-avatar">A</div>
        <div class="message-content">
            <div class="message-sender">Audit Analyst</div>
            <div class="error-message">
                <svg class="error-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/>
                    <line x1="15" y1="9" x2="9" y2="15"/>
                    <line x1="9" y1="9" x2="15" y2="15"/>
                </svg>
                <span class="error-text">${escapeHtml(message)}</span>
            </div>
        </div>
    `;
    messagesDiv.appendChild(msg);
    scrollToBottom();
}

// ------------------------------------------------------------------
// Data Table Renderer
// ------------------------------------------------------------------
function renderDataTable(tableData) {
    const { columns, rows, total_rows } = tableData;

    let headerCells = columns.map(c => `<th>${escapeHtml(c)}</th>`).join('');
    let bodyRows = rows.map(row => {
        let cells = row.map((cell, i) => {
            // Detect status column and add badge
            if (columns[i] && columns[i].toLowerCase() === 'status') {
                const statusClass = cell.toLowerCase().replace(/\s+/g, '');
                return `<td><span class="status-badge ${statusClass}">${escapeHtml(cell)}</span></td>`;
            }
            return `<td>${escapeHtml(cell)}</td>`;
        }).join('');
        return `<tr>${cells}</tr>`;
    }).join('');

    return `
        <div class="data-table-wrapper">
            <div class="data-table-header">
                <span class="data-table-label">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
                        <line x1="3" y1="9" x2="21" y2="9"/>
                        <line x1="3" y1="15" x2="21" y2="15"/>
                        <line x1="9" y1="3" x2="9" y2="21"/>
                        <line x1="15" y1="3" x2="15" y2="21"/>
                    </svg>
                    Query Results
                </span>
                <span class="data-table-count">${total_rows} row${total_rows !== 1 ? 's' : ''}</span>
            </div>
            <div class="data-table-scroll">
                <table class="data-table">
                    <thead><tr>${headerCells}</tr></thead>
                    <tbody>${bodyRows}</tbody>
                </table>
            </div>
        </div>
    `;
}

// ------------------------------------------------------------------
// Simple Markdown Renderer
// ------------------------------------------------------------------
function renderMarkdown(text) {
    if (!text) return '';

    let html = escapeHtml(text);

    // Headers
    html = html.replace(/^### (.+)$/gm, '<h4>$1</h4>');
    html = html.replace(/^## (.+)$/gm, '<h3>$1</h3>');

    // Bold
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');

    // Inline code
    html = html.replace(/`(.+?)`/g, '<code>$1</code>');

    // Unordered lists
    html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>');

    // Markdown tables
    html = renderMarkdownTables(html);

    // Paragraphs: double newlines
    html = html.replace(/\n\n/g, '</p><p>');
    html = '<p>' + html + '</p>';

    // Single newlines inside paragraphs → <br>
    html = html.replace(/\n/g, '<br>');

    // Clean up empty paragraphs
    html = html.replace(/<p>\s*<\/p>/g, '');

    return html;
}

function renderMarkdownTables(html) {
    // Match markdown-style tables in the text
    const tableRegex = /(\|.+\|(?:\r?\n|\r)){2,}/g;
    return html.replace(tableRegex, (match) => {
        const lines = match.trim().split(/\r?\n/).filter(l => l.trim());
        if (lines.length < 2) return match;

        // Check if second line is a separator
        const isSeparator = /^\|[\s\-:|]+\|$/.test(lines[1]);
        if (!isSeparator) return match;

        const headers = lines[0].split('|').filter(c => c.trim()).map(c => c.trim());
        const dataLines = lines.slice(2);

        let headerHtml = headers.map(h => `<th>${h}</th>`).join('');
        let bodyHtml = dataLines.map(line => {
            const cells = line.split('|').filter(c => c.trim()).map(c => c.trim());
            return '<tr>' + cells.map(c => `<td>${c}</td>`).join('') + '</tr>';
        }).join('');

        return `
            <div class="data-table-wrapper" style="margin: 8px 0;">
                <div class="data-table-scroll">
                    <table class="data-table">
                        <thead><tr>${headerHtml}</tr></thead>
                        <tbody>${bodyHtml}</tbody>
                    </table>
                </div>
            </div>
        `;
    });
}

// ------------------------------------------------------------------
// Utilities
// ------------------------------------------------------------------
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function copySQL(elementId) {
    const el = document.getElementById(elementId);
    if (el) {
        navigator.clipboard.writeText(el.textContent).then(() => {
            // Brief visual feedback
            const btn = el.parentElement.querySelector('.sql-block-copy');
            if (btn) {
                const original = btn.textContent;
                btn.textContent = 'Copied!';
                setTimeout(() => btn.textContent = original, 1500);
            }
        });
    }
}

function scrollToBottom() {
    chatContainer.scrollTop = chatContainer.scrollHeight;
}
