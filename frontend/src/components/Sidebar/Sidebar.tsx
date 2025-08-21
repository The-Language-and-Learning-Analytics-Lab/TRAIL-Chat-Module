import React, { useState } from 'react';
import { Settings2Icon, UserIcon, ClipboardListIcon, ChevronLeftIcon, ChevronRightIcon, SaveIcon } from 'lucide-react';
import ModelTab from './ModelTab';
import PersonalityTab from './PersonalityTab';
import TaskTab from './TaskTab';
const Sidebar = ({
  activeTab,
  setActiveTab,
  modelConfig,
  setModelConfig,
  personalityConfig,
  setPersonalityConfig,
  taskConfig,
  setTaskConfig,
  isCollapsed,
  toggleSidebar
}) => {
  const [saveStatus, setSaveStatus] = useState(null);
  const tabs = [{
    id: 'model',
    icon: <Settings2Icon size={18} />,
    label: 'Model'
  }, {
    id: 'personality',
    icon: <UserIcon size={18} />,
    label: 'Personality'
  }, {
    id: 'task',
    icon: <ClipboardListIcon size={18} />,
    label: 'Task'
  }];
  const renderTabContent = () => {
    if (isCollapsed) return null;
    switch (activeTab) {
      case 'model':
        return <ModelTab config={modelConfig} setConfig={setModelConfig} />;
      case 'personality':
        return <PersonalityTab config={personalityConfig} setConfig={setPersonalityConfig} />;
      case 'task':
        return <TaskTab config={taskConfig} setConfig={setTaskConfig} />;
      default:
        return null;
    }
  };
  const saveConfiguration = async () => {
    try {
      console.log('Saving configuration:', modelConfig, personalityConfig, taskConfig);
      const response = await fetch('http://localhost:3000/api/playground/config', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          modelConfig,
          personalityConfig,
          taskConfig
        })
      });
      const result = await response.json();
      if (result.status === 'success') {
        setSaveStatus('success');
        setTimeout(() => setSaveStatus(null), 2000);
      } else {
        setSaveStatus('error');
        setTimeout(() => setSaveStatus(null), 3000);
      }
    } catch (err) {
      setSaveStatus('error');
      setTimeout(() => setSaveStatus(null), 3000);
    }
  };
  return <div className={`bg-white border-r border-gray-100 flex flex-col h-full shadow-sm transition-all duration-300 ease-in-out rounded-l-lg mr-3 ${isCollapsed ? 'w-16' : 'w-80'}`}>
      <div className={`p-4 border-b border-gray-100 flex items-center justify-between ${isCollapsed ? 'justify-center' : ''}`}>
        {!isCollapsed && <h1 className="text-lg font-medium text-gray-800">Configuration</h1>}
        <button onClick={toggleSidebar} className="p-1.5 rounded-md text-gray-500 hover:text-gray-700 hover:bg-gray-100 transition-colors">
          {isCollapsed ? <ChevronRightIcon size={18} /> : <ChevronLeftIcon size={18} />}
        </button>
      </div>
      <div className={`flex ${isCollapsed ? 'flex-col' : ''} border-b border-gray-100`}>
        {tabs.map(tab => <button key={tab.id} className={`${isCollapsed ? 'py-4 flex justify-center' : 'flex-1 py-3 flex flex-col items-center justify-center'} text-sm font-medium transition-colors ${activeTab === tab.id ? 'text-gray-800 border-b-2 border-gray-700 bg-gray-50' : 'text-gray-500 hover:text-gray-700 hover:bg-gray-50'}`} onClick={() => setActiveTab(tab.id)} title={isCollapsed ? tab.label : ''}>
            <span className={isCollapsed ? '' : 'mb-1'}>{tab.icon}</span>
            {!isCollapsed && <span>{tab.label}</span>}
          </button>)}
      </div>
      <div className="flex-1 overflow-y-auto p-6">{renderTabContent()}</div>
      {!isCollapsed && <div className="p-4 border-t border-gray-100 bg-gray-50">
          <button onClick={saveConfiguration} className="w-full py-2.5 px-4 bg-gray-700 hover:bg-gray-800 text-white rounded-lg shadow-sm transition-colors flex items-center justify-center font-medium">
            <SaveIcon size={16} className="mr-2" />
            Save Configuration
          </button>
        </div>}
      {!isCollapsed && saveStatus === 'success' && (
        <div className="px-4 py-2 bg-green-100 text-green-800 rounded-b-lg text-center text-sm font-medium transition-all duration-300">
          Configuration saved successfully!
        </div>
      )}
      {!isCollapsed && saveStatus === 'error' && (
        <div className="px-4 py-2 bg-red-100 text-red-800 rounded-b-lg text-center text-sm font-medium transition-all duration-300">
          Error saving configuration. Please try again.
        </div>
      )}
    </div>;
};
export default Sidebar;