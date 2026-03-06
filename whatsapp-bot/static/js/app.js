// WhatsApp Style Clone Bot — Frontend

let autoModeActive = false;
let autoPoller = null;
let selectedFile = null;

// --- API Key ---
async function setApiKey() {
    const key = document.getElementById('api-key').value.trim();
    if (!key) return;

    const status = document.getElementById('api-status');
    status.className = 'status loading';
    status.textContent = 'Connecting...';

    try {
        const res = await fetch('/api/set-key', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: key }),
        });
        const data = await res.json();

        if (res.ok) {
            status.className = 'status success';
            status.textContent = 'Connected';
            enableChatIfReady();
        } else {
            status.className = 'status error';
            status.textContent = data.error;
        }
    } catch (e) {
        status.className = 'status error';
        status.textContent = 'Connection failed';
    }
}

// --- File Upload ---
const uploadArea = document.getElementById('upload-area');
const fileInput = document.getElementById('chat-file');

uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('dragover');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('dragover');
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        handleFileSelect();
    }
});

fileInput.addEventListener('change', handleFileSelect);

function handleFileSelect() {
    const file = fileInput.files[0];
    if (!file) return;

    selectedFile = file;
    uploadArea.classList.add('has-file');
    uploadArea.querySelector('.upload-content').innerHTML = `
        <div class="upload-icon">✓</div>
        <p>${file.name}</p>
        <p class="hint">${(file.size / 1024).toFixed(1)} KB</p>
    `;
    document.getElementById('upload-btn').disabled = false;
}

async function uploadChat() {
    const yourName = document.getElementById('your-name').value.trim();
    if (!yourName) {
        showStatus('upload-status', 'Enter your name as it appears in the chat', 'error');
        return;
    }
    if (!selectedFile) {
        showStatus('upload-status', 'Select a chat file first', 'error');
        return;
    }

    const btn = document.getElementById('upload-btn');
    btn.disabled = true;
    btn.textContent = 'Analyzing...';
    showStatus('upload-status', 'Parsing chat and analyzing your writing style...', 'loading');

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('your_name', yourName);

    const otherName = document.getElementById('other-name').value.trim();
    if (otherName) formData.append('other_name', otherName);

    try {
        const res = await fetch('/api/upload', {
            method: 'POST',
            body: formData,
        });
        const data = await res.json();

        if (res.ok) {
            showStatus('upload-status', `Analyzed ${data.stats.total_messages} messages`, 'success');
            showStyleSummary(data.stats, data.style_summary);
            setupChat(data.stats.your_name, data.stats.other_name);
            btn.textContent = 'Re-analyze';
        } else {
            showStatus('upload-status', data.error, 'error');
            btn.textContent = 'Analyze Chat';
        }
    } catch (e) {
        showStatus('upload-status', 'Upload failed: ' + e.message, 'error');
        btn.textContent = 'Analyze Chat';
    }

    btn.disabled = false;
}

function showStyleSummary(stats, summary) {
    const section = document.getElementById('style-section');
    const container = document.getElementById('style-summary');

    let html = `<div class="style-item"><strong>${stats.your_messages}</strong> of your messages analyzed</div>`;
    html += `<div class="style-item"><strong>${stats.conversation_pairs}</strong> conversation exchanges learned</div>`;

    if (summary) {
        summary.forEach(item => {
            html += `<div class="style-item">${item}</div>`;
        });
    }

    container.innerHTML = html;
    section.classList.remove('hidden');
    document.getElementById('auto-section').classList.remove('hidden');
}

function setupChat(yourName, otherName) {
    document.getElementById('chat-title').textContent = `${yourName} (clone)`;
    document.getElementById('chat-subtitle').textContent = `Chatting with ${otherName}`;

    const messages = document.getElementById('messages');
    messages.innerHTML = `
        <div class="message incoming">
            <div class="sender">System</div>
            Style learned! Type messages as <strong>${otherName}</strong> and the bot will respond as <strong>${yourName}</strong>.
        </div>
    `;

    enableChatIfReady();
}

function enableChatIfReady() {
    const apiSet = document.getElementById('api-status').classList.contains('success');
    const input = document.getElementById('message-input');
    const sendBtn = document.getElementById('send-btn');

    // Enable if API is set (chat loading is checked server-side)
    input.disabled = false;
    sendBtn.disabled = false;
}

// --- Chat ---
async function sendMessage() {
    const input = document.getElementById('message-input');
    const message = input.value.trim();
    if (!message) return;

    input.value = '';
    input.style.height = 'auto';

    addMessage(message, 'incoming');

    // Show typing indicator
    const typingId = addMessage('typing...', 'outgoing typing');

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message }),
        });
        const data = await res.json();

        removeMessage(typingId);

        if (res.ok) {
            addMessage(data.reply, 'outgoing');
        } else {
            addMessage(`Error: ${data.error}`, 'incoming');
        }
    } catch (e) {
        removeMessage(typingId);
        addMessage(`Error: ${e.message}`, 'incoming');
    }
}

function addMessage(text, className) {
    const messages = document.getElementById('messages');
    const welcome = messages.querySelector('.welcome-message');
    if (welcome) welcome.remove();

    const div = document.createElement('div');
    const id = 'msg-' + Date.now() + Math.random();
    div.id = id;
    div.className = `message ${className}`;

    const now = new Date();
    const time = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    div.innerHTML = `${escapeHtml(text)}<div class="time">${time}</div>`;
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;

    return id;
}

function removeMessage(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }

    // Auto-resize textarea
    const textarea = e.target;
    setTimeout(() => {
        textarea.style.height = 'auto';
        textarea.style.height = Math.min(textarea.scrollHeight, 120) + 'px';
    }, 0);
}

async function resetChat() {
    try {
        await fetch('/api/reset', { method: 'POST' });
        const messages = document.getElementById('messages');
        messages.innerHTML = `
            <div class="message incoming">
                <div class="sender">System</div>
                Conversation reset. Start fresh!
            </div>
        `;
    } catch (e) {
        console.error('Reset failed:', e);
    }
}

// --- Autonomous Mode ---
async function toggleAutoMode() {
    const btn = document.getElementById('auto-btn');

    if (!autoModeActive) {
        const delay = parseInt(document.getElementById('auto-delay').value);
        try {
            const res = await fetch('/api/auto/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ delay }),
            });
            if (res.ok) {
                autoModeActive = true;
                btn.textContent = 'Stop Auto Mode';
                btn.classList.add('active');
                showStatus('auto-status', '<span class="auto-indicator"></span> Auto mode running', 'success');
                startAutoPoller();
            }
        } catch (e) {
            showStatus('auto-status', 'Failed to start', 'error');
        }
    } else {
        try {
            await fetch('/api/auto/stop', { method: 'POST' });
        } catch (e) { /* ignore */ }
        autoModeActive = false;
        btn.textContent = 'Start Auto Mode';
        btn.classList.remove('active');
        showStatus('auto-status', 'Auto mode stopped', '');
        stopAutoPoller();
    }
}

function startAutoPoller() {
    stopAutoPoller();
    autoPoller = setInterval(pollAutoResponses, 1500);
}

function stopAutoPoller() {
    if (autoPoller) {
        clearInterval(autoPoller);
        autoPoller = null;
    }
}

async function pollAutoResponses() {
    try {
        const res = await fetch('/api/auto/status');
        const data = await res.json();

        if (data.responses && data.responses.length > 0) {
            data.responses.forEach(r => {
                addMessage(r.incoming, 'incoming');
                setTimeout(() => addMessage(r.reply, 'outgoing'), 300);
            });
        }

        if (!data.active && autoModeActive) {
            autoModeActive = false;
            document.getElementById('auto-btn').textContent = 'Start Auto Mode';
            document.getElementById('auto-btn').classList.remove('active');
            stopAutoPoller();
        }
    } catch (e) { /* ignore polling errors */ }
}

// In auto mode, messages go to the queue instead
const originalSendMessage = sendMessage;

async function sendMessage() {
    const input = document.getElementById('message-input');
    const message = input.value.trim();
    if (!message) return;

    input.value = '';
    input.style.height = 'auto';

    if (autoModeActive) {
        addMessage(message, 'incoming');
        try {
            await fetch('/api/auto/send', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message }),
            });
        } catch (e) {
            addMessage(`Error: ${e.message}`, 'incoming');
        }
    } else {
        addMessage(message, 'incoming');
        const typingId = addMessage('typing...', 'outgoing typing');

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message }),
            });
            const data = await res.json();
            removeMessage(typingId);

            if (res.ok) {
                addMessage(data.reply, 'outgoing');
            } else {
                addMessage(`Error: ${data.error}`, 'incoming');
            }
        } catch (e) {
            removeMessage(typingId);
            addMessage(`Error: ${e.message}`, 'incoming');
        }
    }
}

// --- Load Profile ---
async function loadProfile() {
    try {
        const res = await fetch('/api/load-profile', { method: 'POST' });
        const data = await res.json();

        if (res.ok) {
            setupChat(data.your_name, data.other_name);
            showStatus('upload-status', 'Previous profile loaded', 'success');
        } else {
            showStatus('upload-status', data.error, 'error');
        }
    } catch (e) {
        showStatus('upload-status', 'Failed to load profile', 'error');
    }
}

// --- Utility ---
function showStatus(id, message, type) {
    const el = document.getElementById(id);
    el.className = `status ${type}`;
    el.innerHTML = message;
}
