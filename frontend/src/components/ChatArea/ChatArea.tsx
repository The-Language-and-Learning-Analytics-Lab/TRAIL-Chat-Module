import React, { useEffect, useRef } from 'react';
import MessageInput from './MessageInput';
import { UserIcon, BotIcon, Trash2 } from 'lucide-react'; // Using Trash2 for clear icon

const ChatArea = ({ messages, sendMessage, clearChat, sidebarCollapsed }) => {
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  return (
    <div className={`flex-1 flex flex-col h-full bg-gray-50 transition-all duration-300 ml-3 rounded-r-lg`}>
      {/* Header with Clear Chat Button */}
      <div className="flex justify-end px-6 md:px-10 pt-4 pb-2">
        <button
          onClick={clearChat}
          className="flex items-center space-x-2 text-sm text-gray-600 hover:text-red-600 transition-colors"
          title="Clear Chat"
        >
          <Trash2 size={16} />
          <span>Clear Chat</span>
        </button>
      </div>

      {/* Messages */}
      <div
        className="flex-1 overflow-y-auto px-6 md:px-10 py-6 space-y-6"
        style={{ maxHeight: 'calc(100% - 140px)' }} // Adjusted for header + input
      >
        {messages.map((message, index) => (
          <div key={index} className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[85%] rounded-2xl px-6 py-4 shadow-sm ${
                message.role === 'user' ? 'bg-gray-700 text-white' : 'bg-white text-gray-800'
              }`}
            >
              <div className="flex items-start">
                <div className="flex-shrink-0 mr-3">
                  {message.role === 'user' ? (
                    <div className="w-7 h-7 rounded-full bg-gray-600 flex items-center justify-center">
                      <UserIcon size={14} className="text-white" />
                    </div>
                  ) : (
                    <div className="w-7 h-7 rounded-full bg-gray-100 flex items-center justify-center">
                      <BotIcon size={14} className="text-gray-600" />
                    </div>
                  )}
                </div>
                <div>
                  <p className="whitespace-pre-wrap text-sm leading-relaxed">{message.content}</p>
                </div>
              </div>
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <MessageInput sendMessage={sendMessage} />
    </div>
  );
};

export default ChatArea;
