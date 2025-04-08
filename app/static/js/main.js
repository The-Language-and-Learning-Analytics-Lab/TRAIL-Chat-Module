import SocketHandler from './socket-handler.js';
import UIHandler from './ui-handler.js';
import PersonalityHandler from './personality-handler.js';

class ChatApp {
    constructor() {
        this.username = document.getElementById('username').textContent;
        this.roomId = document.getElementById('roomId').textContent;
        
        // Initialize handlers
        this.socketHandler = new SocketHandler(this.username, this.roomId);
        this.uiHandler = new UIHandler(this.socketHandler);
        this.personalityHandler = new PersonalityHandler(this.socketHandler, this.uiHandler);
        
        // Initialize the application
        this.initialize();
    }
    
    async initialize() {
        try {
            // Initialize socket connection
            await this.socketHandler.initialize();
            
            // Setup UI event listeners
            this.uiHandler.setupEventListeners();
            
            // Setup personality event listeners
            this.personalityHandler.setupEventListeners();
            
            // Load message history
            await this.uiHandler.loadMessageHistory(this.roomId);
            
            console.log('Chat application initialized successfully');
        } catch (error) {
            console.error('Error initializing chat application:', error);
            this.uiHandler.addMessage({
                type: 'system',
                content: 'Error initializing chat application. Please refresh the page.'
            });
        }
    }
}

// Initialize the application when the DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.chatApp = new ChatApp();
}); 