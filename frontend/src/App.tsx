import React from 'react';
import ChatInterface from './components/ChatInterface';
import Navbar from './components/Navbar';
export function App() {
  return <div className="w-full h-screen bg-gray-50 font-sans flex flex-col">
      <Navbar />
      <div className="flex-1 overflow-hidden">
        <ChatInterface />
      </div>
    </div>;
}