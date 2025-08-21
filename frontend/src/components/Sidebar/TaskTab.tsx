import React from 'react';
const TaskTab = ({
  config,
  setConfig
}) => {
  const handleChange = e => {
    setConfig({
      ...config,
      description: e.target.value
    });
  };
  const examples = ['Help me brainstorm ideas for a new mobile app', 'Assist me with writing technical documentation', 'Act as a coding partner to debug my React application', 'Collaborate on creating a marketing strategy for my startup'];
  const applyExample = example => {
    setConfig({
      ...config,
      description: example
    });
  };
  return <div className="space-y-8">
      <h2 className="text-lg font-medium text-gray-800">Task Definition</h2>
      <div className="space-y-6">
        <div>
          <label htmlFor="taskDescription" className="block text-sm font-medium text-gray-700 mb-2">
            What would you like to collaborate on?
          </label>
          <textarea id="taskDescription" name="description" value={config.description} onChange={handleChange} rows={6} placeholder="Describe the task or goal you want to achieve with the AI assistant..." className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent bg-white transition-all duration-200 resize-none" />
          <p className="mt-2 text-xs text-gray-500">
            Setting a clear task helps the AI assistant understand your goals
            and provide more relevant responses.
          </p>
        </div>
        <div className="pt-2">
          <h3 className="text-sm font-medium text-gray-700 mb-3">
            Example Tasks
          </h3>
          <div className="space-y-3">
            {examples.map((example, index) => <button key={index} onClick={() => applyExample(example)} className="w-full text-left px-4 py-3 text-sm bg-gray-50 hover:bg-purple-50 rounded-lg transition-colors border border-gray-100 hover:border-purple-200">
                {example}
              </button>)}
          </div>
        </div>
      </div>
    </div>;
};
export default TaskTab;