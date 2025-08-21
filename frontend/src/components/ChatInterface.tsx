import React, { useState } from 'react';
import Sidebar from './Sidebar/Sidebar';
import ChatArea from './ChatArea/ChatArea';
const ChatInterface = () => {
  const [activeTab, setActiveTab] = useState('model');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [messages, setMessages] = useState([{
    role: 'assistant',
    content: 'Hello! How can I assist you today?'
  }]);
  const [modelConfig, setModelConfig] = useState({
    model: 'gpt-4',
    temperature: 0.7,
    maxTokens: 2048
  });
  const defaultIndividualTraits = {
    emotional_stability: { adjustment: "high", self_esteem: "medium" },
    extraversion: {
      dominance: "medium",
      affiliation: "high",
      social_perceptiveness: "high",
      expressivity: "medium"
    },
    openness: { flexibility: "high" },
    agreeableness: { trust: "high", cooperation: "high" },
    conscientiousness: { dependability: "medium", achievement: "medium" }
  };
  const [personalityConfig, setPersonalityConfig] = useState({
    preset: 'inclusive',
    tone: 'Neutral',
    verbosity: 'Brief',
    individual_traits: defaultIndividualTraits
  });
  const [taskConfig, setTaskConfig] = useState({
    task: ''
  });
  
  const sendMessage = async (content) => {
    if (!content.trim()) return;

    // Add user message immediately
    const newMessage = { role: 'user', content };
    setMessages([...messages, newMessage]);

    try {
      const response = await fetch('http://localhost:3000/api/playground/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: content })
      });

      const result = await response.json();

      if (result.status === 'success') {
        const aiMessage = {
          role: 'assistant',
          content: result.response  // this comes from your backend
        };
        setMessages(prev => [...prev, aiMessage]);
      } else {
        console.error('Error from backend:', result.message);
        // Optionally show AI error message
        setMessages(prev => [...prev, { role: 'assistant', content: 'Error: ' + result.message }]);
      }
    } catch (err) {
      console.error('Fetch error:', err);
      setMessages(prev => [...prev, { role: 'assistant', content: 'Error: Could not reach server.' }]);
    }
  };

  const toggleSidebar = () => {
    setSidebarCollapsed(!sidebarCollapsed);
  };

  const clearChat = () => {
    setMessages([{
      role: 'assistant',
      content: 'Hello! How can I assist you today?'
    }]);
  };

  
  return <div className="flex h-full overflow-hidden bg-gray-50 px-4 md:px-6 lg:px-8">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        modelConfig={modelConfig}
        setModelConfig={setModelConfig}
        personalityConfig={personalityConfig}
        setPersonalityConfig={setPersonalityConfig}
        taskConfig={taskConfig}
        setTaskConfig={setTaskConfig}
        isCollapsed={sidebarCollapsed}
        toggleSidebar={toggleSidebar}
      />
      <ChatArea messages={messages} sendMessage={sendMessage} sidebarCollapsed={sidebarCollapsed} clearChat={clearChat}/>
    </div>;
};
export default ChatInterface;