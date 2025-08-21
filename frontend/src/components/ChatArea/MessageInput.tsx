import React, { useState } from 'react';
import { SendIcon } from 'lucide-react';
const MessageInput = ({
  sendMessage
}) => {
  const [message, setMessage] = useState('');
  const handleSubmit = e => {
    e.preventDefault();
    if (message.trim()) {
      sendMessage(message);
      setMessage('');
    }
  };
  return <form onSubmit={handleSubmit} className="relative">
      <input type="text" value={message} onChange={e => setMessage(e.target.value)} placeholder="Type your message..." className="w-full px-6 py-4 pr-14 border border-gray-200 rounded-full bg-gray-50 focus:outline-none focus:ring-2 focus:ring-gray-400 focus:bg-white transition-all duration-200 shadow-sm" />
      <button type="submit" className="absolute right-2 top-1/2 transform -translate-y-1/2 p-2.5 text-white bg-gray-700 rounded-full hover:bg-gray-800 transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500 disabled:opacity-50" disabled={!message.trim()}>
        <SendIcon size={16} />
      </button>
    </form>;
};
export default MessageInput;