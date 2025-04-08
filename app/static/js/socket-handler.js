class SocketHandler {
    constructor(username, roomId) {
        this.username = username;
        this.roomId = roomId;
        this.socket = null;
        this.messageHandlers = new Map();
        this.participantColors = new Map();
    }

    initialize() {
        this.socket = io({
            reconnection: true,
            reconnectionAttempts: 5,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000,
            timeout: 20000,
        });

        this.setupEventListeners();
    }

    setupEventListeners() {
        this.socket.on('connect', () => {
            console.log('Connected to server');
            this.socket.emit('join', this.roomId);
            this.triggerMessageHandler('system', 'Connected to server');
        });

        this.socket.on('connect_error', (error) => {
            console.log('Connection error:', error);
            this.triggerMessageHandler('system', 'Connection error. Attempting to reconnect...');
        });

        this.socket.on('reconnect', (attemptNumber) => {
            console.log('Reconnected after', attemptNumber, 'attempts');
            this.socket.emit('join', this.roomId);
            this.triggerMessageHandler('system', 'Reconnected to server');
        });

        this.socket.on('disconnect', (reason) => {
            console.log('Disconnected:', reason);
            this.triggerMessageHandler('system', 'Disconnected from server. Attempting to reconnect...');
        });

        this.socket.on('message', (data) => {
            console.log('Received message:', data);
            if (data && data.user && (data.text || data.text === '')) {
                if (data.user !== this.username || data.user === 'AI' || data.user === 'System') {
                    this.triggerMessageHandler('message', data);
                }
            }
        });

        this.socket.on('update_participants', (data) => {
            this.triggerMessageHandler('participants', data);
        });

        this.socket.on('personality_updated', (data) => {
            this.triggerMessageHandler('personality', data);
        });
    }

    registerMessageHandler(type, handler) {
        this.messageHandlers.set(type, handler);
    }

    triggerMessageHandler(type, data) {
        const handler = this.messageHandlers.get(type);
        if (handler) {
            handler(data);
        }
    }

    sendMessage(message) {
        if (message.trim()) {
            const messageData = {
                text: message,
                user: this.username,
                room_id: this.roomId
            };
            
            this.socket.emit('message', messageData);
            return messageData;
        }
        return null;
    }

    updatePersonality(personality) {
        this.socket.emit('update_personality', personality);
    }

    generateParticipantColor(participantName) {
        if (participantName === 'System') return null;
        
        let hash = 0;
        for (let i = 0; i < participantName.length; i++) {
            hash = participantName.charCodeAt(i) + ((hash << 5) - hash);
        }
        
        const h = hash % 360;
        return `hsl(${h}, 70%, 45%)`;
    }

    getParticipantColor(participantName) {
        if (!this.participantColors.has(participantName)) {
            this.participantColors.set(participantName, this.generateParticipantColor(participantName));
        }
        return this.participantColors.get(participantName);
    }
}

export default SocketHandler; 