/**
 * RashBot Chat Widget for kprsnt.in
 * Floating AI chatbot backed by /api/chat_agent (Gemini, grounded on the
 * portfolio knowledge base).
 */
(function () {
    'use strict';

    const SUGGESTIONS = [
        "Why hire Prashanth for an AI Engineer role?",
        "What autonomous multi-agent systems has he built?",
        "How does his 9-yr Optum compliance background help?",
        "What is his production tech stack?",
        "How can I interview or contact him?"
    ];

    let isOpen = false;
    let isLoading = false;
    let history = [];

    /** Inject chat widget HTML */
    function init() {
        const html = `
        <button class="chat-bubble" id="chat-bubble" aria-label="Chat with AI">
            <span class="pulse-ring"></span>
            <i class="fas fa-comment-dots"></i>
        </button>
        <div class="chat-panel" id="chat-panel">
            <div class="chat-header">
                <div class="chat-header-avatar">🤖</div>
                <div class="chat-header-info">
                    <h4>RashBot</h4>
                    <p>AI-powered · Ask me anything</p>
                </div>
            </div>
            <div class="chat-messages" id="chat-messages">
                <div class="chat-msg bot">Hey! I'm RashBot — Prashanth's AI assistant. Ask me anything about his projects, skills, or experience. 🚀</div>
            </div>
            <div class="chat-suggestions" id="chat-suggestions">
                ${SUGGESTIONS.map(s => `<div class="chat-suggestion-pill" onclick="window._chatWidget.askSuggestion('${s}')">${s}</div>`).join('')}
            </div>
            <div class="chat-input-area">
                <input type="text" class="chat-input" id="chat-input" placeholder="Ask RashBot anything..." maxlength="300" />
                <button class="chat-send" id="chat-send" aria-label="Send message">
                    <i class="fas fa-paper-plane"></i>
                </button>
            </div>
        </div>`;

        const container = document.createElement('div');
        container.innerHTML = html;
        document.body.appendChild(container);

        // Event listeners
        document.getElementById('chat-bubble').addEventListener('click', togglePanel);
        document.getElementById('chat-send').addEventListener('click', sendMessage);
        document.getElementById('chat-input').addEventListener('keydown', function (e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });
    }

    /** Toggle chat panel */
    function togglePanel() {
        isOpen = !isOpen;
        const panel = document.getElementById('chat-panel');
        const bubble = document.getElementById('chat-bubble');

        panel.classList.toggle('open', isOpen);
        bubble.classList.toggle('open', isOpen);
        bubble.innerHTML = isOpen
            ? '<i class="fas fa-times"></i>'
            : '<span class="pulse-ring"></span><i class="fas fa-comment-dots"></i>';

        if (isOpen) {
            setTimeout(() => document.getElementById('chat-input').focus(), 300);
        }
    }

    /** Add message to chat */
    function addMessage(text, isUser) {
        const messages = document.getElementById('chat-messages');
        const msg = document.createElement('div');
        msg.className = `chat-msg ${isUser ? 'user' : 'bot'}`;
        msg.textContent = text;
        messages.appendChild(msg);
        messages.scrollTop = messages.scrollHeight;
    }

    /** Show typing indicator */
    function showTyping() {
        const messages = document.getElementById('chat-messages');
        const typing = document.createElement('div');
        typing.className = 'chat-typing';
        typing.id = 'chat-typing';
        typing.innerHTML = '<span></span><span></span><span></span>';
        messages.appendChild(typing);
        messages.scrollTop = messages.scrollHeight;
    }

    /** Remove typing indicator */
    function hideTyping() {
        const el = document.getElementById('chat-typing');
        if (el) el.remove();
    }

    /** Send message to API */
    async function sendMessage() {
        if (isLoading) return;

        const input = document.getElementById('chat-input');
        const query = input.value.trim();
        if (!query) return;

        input.value = '';
        addMessage(query, true);

        // Hide suggestions after first message
        const suggestions = document.getElementById('chat-suggestions');
        if (suggestions) suggestions.style.display = 'none';

        isLoading = true;
        document.getElementById('chat-send').disabled = true;
        showTyping();

        try {
            const response = await fetch('/api/chat_agent', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                // The question goes in `message` only; `history` holds the
                // earlier turns (last 4 exchanges). Sending it in both made the
                // model read every question twice.
                body: JSON.stringify({ message: query, history: history.slice(-8) })
            });
            const data = await response.json().catch(() => ({}));

            hideTyping();

            if (!response.ok) {
                // e.g. 429 "Too many requests. Please wait 20s." is worth
                // showing as it is; it is not a connection problem.
                addMessage(data.error || 'Connection error. Please try again.', false);
            } else {
                const answer = String(data.response || '').trim();
                // addMessage() sets textContent: the answer is model output and
                // must never be parsed as HTML. CSS keeps its line breaks.
                addMessage(answer || "Sorry, I couldn't generate a response.", false);
                if (answer) {
                    // Only answered turns become history, so a failed request
                    // does not leave a dangling question in the next one.
                    history.push({ role: 'user', content: query }, { role: 'assistant', content: answer });
                }
            }
        } catch (err) {
            hideTyping();
            addMessage('Connection error. Please try again.', false);
        }

        isLoading = false;
        document.getElementById('chat-send').disabled = false;
        document.getElementById('chat-input').focus();
    }

    /** Handle suggestion click */
    function askSuggestion(text) {
        document.getElementById('chat-input').value = text;
        sendMessage();
    }

    // Public API
    window._chatWidget = { askSuggestion };

    // Init on DOM ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
