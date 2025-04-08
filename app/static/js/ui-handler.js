class UIHandler {
    constructor(socketHandler) {
        this.socketHandler = socketHandler;
        this.messages = document.getElementById('messages');
        this.messageInput = document.getElementById('messageInput');
        this.sendButton = document.getElementById('sendButton');
        this.participantsList = document.querySelector('.participants-list');
        this.loadingOverlay = document.getElementById('loadingOverlay');
        
        this.setupEventListeners();
    }

    setupEventListeners() {
        this.sendButton.addEventListener('click', () => this.sendMessage());
        this.messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendMessage();
            }
        });

        // Register socket message handlers
        this.socketHandler.registerMessageHandler('message', (data) => this.addMessage(data));
        this.socketHandler.registerMessageHandler('system', (text) => this.addMessage({ user: 'System', text }));
        this.socketHandler.registerMessageHandler('participants', (data) => this.updateParticipants(data));
        this.socketHandler.registerMessageHandler('personality', (data) => this.updatePersonality(data));
    }

    sendMessage() {
        const message = this.messageInput.value.trim();
        if (message) {
            const messageData = this.socketHandler.sendMessage(message);
            if (messageData) {
                this.addMessage(messageData);
                this.messageInput.value = '';
            }
        }
    }

    addMessage(data) {
        if (!data.user || !data.text) {
            console.log("Skipping message with undefined data:", data);
            return;
        }
        
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${data.user === this.socketHandler.username ? 'user' : data.user === 'System' ? 'system' : 'assistant'}`;
        
        const senderDiv = document.createElement('div');
        senderDiv.className = 'sender';
        senderDiv.textContent = data.user;
        
        if (data.user !== this.socketHandler.username && data.user !== 'System') {
            senderDiv.style.color = this.socketHandler.getParticipantColor(data.user);
        }
        
        const textDiv = document.createElement('div');
        textDiv.textContent = data.text;
        
        messageDiv.appendChild(senderDiv);
        messageDiv.appendChild(textDiv);
        this.messages.appendChild(messageDiv);
        
        this.messages.scrollTop = this.messages.scrollHeight;
    }

    updateParticipants(data) {
        if (!this.participantsList) return;
        
        this.participantsList.innerHTML = '';
        data.participants.forEach(participant => {
            const li = document.createElement('li');
            li.className = 'participant';
            li.textContent = participant;
            this.participantsList.appendChild(li);
        });
    }

    updatePersonality(data) {
        const nameElement = document.querySelector('.personality-header span');
        const descriptionElement = document.querySelector('.personality-description');
        
        if (nameElement && data.name) {
            nameElement.textContent = 'AI Personality: ' + data.name;
        }
        
        if (descriptionElement && data.description) {
            descriptionElement.textContent = data.description;
        }
        
        if (data.traits) {
            this.updateTraits(data.traits);
        }
        
        this.hideLoadingOverlay();
        this.closeModal();
    }

    updateTraits(traits) {
        for (const [traitName, subcomponents] of Object.entries(traits)) {
            const traitElement = document.querySelector(`[data-trait="${traitName}"]`);
            if (traitElement) {
                const subcomponentsList = traitElement.querySelector('.subcomponents-list');
                if (subcomponentsList) {
                    subcomponentsList.innerHTML = '';
                    
                    for (const [subcomponent, level] of Object.entries(subcomponents)) {
                        const subItem = document.createElement('div');
                        subItem.className = 'subcomponent-item';
                        
                        const nameSpan = document.createElement('span');
                        nameSpan.className = 'subcomponent-name';
                        nameSpan.textContent = subcomponent.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase()) + ':';
                        
                        const levelSpan = document.createElement('span');
                        levelSpan.className = `trait-level-category level-${level}`;
                        levelSpan.textContent = level.charAt(0).toUpperCase() + level.slice(1);
                        
                        subItem.appendChild(nameSpan);
                        subItem.appendChild(levelSpan);
                        subcomponentsList.appendChild(subItem);
                    }
                }
            }
        }
    }

    showLoadingOverlay() {
        if (this.loadingOverlay) {
            this.loadingOverlay.style.display = 'flex';
        }
    }

    hideLoadingOverlay() {
        if (this.loadingOverlay) {
            this.loadingOverlay.style.display = 'none';
        }
    }

    openModal() {
        document.getElementById('personalityModal').style.display = 'block';
    }

    closeModal() {
        document.getElementById('personalityModal').style.display = 'none';
    }

    copyShareLink() {
        const shareLink = document.getElementById('shareLink');
        shareLink.select();
        document.execCommand('copy');
        
        const copyButton = document.querySelector('.copy-button');
        const originalText = copyButton.textContent;
        copyButton.textContent = 'Copied!';
        setTimeout(() => {
            copyButton.textContent = originalText;
        }, 2000);
    }

    loadMessageHistory(roomId) {
        fetch(`/api/rooms/${roomId}/messages`)
            .then(response => response.json())
            .then(messages => {
                messages.forEach(msg => {
                    if (!msg.user_id || !msg.content) return;
                    
                    if (msg.user_id != this.socketHandler.username && msg.role != 'system'){
                        msg.role = 'assistant'
                    }

                    this.addMessage({
                        user: msg.user_id,
                        text: msg.content,
                        role: msg.role
                    });
                });
            })
            .catch(error => {
                console.error("Error loading messages:", error);
                this.addMessage({
                    user: 'System',
                    text: 'Error loading previous messages'
                });
            });
    }
}

export default UIHandler; 