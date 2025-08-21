import React, { useState } from 'react';
import { EyeIcon, EyeOffIcon } from 'lucide-react';
const ModelTab = ({
  config,
  setConfig
}) => {
  const handleChange = e => {
    const {
      name,
      value
    } = e.target;
    let newValue = value;
    if (name === 'temperature' || name === 'maxTokens') {
      newValue = parseFloat(value);
    }
    setConfig({
      ...config,
      [name]: newValue
    });
  };
  return <div className="space-y-8">
      <h2 className="text-lg font-medium text-gray-800">Model Configuration</h2>
      <div className="space-y-6">
        <div>
          <label htmlFor="model" className="block text-sm font-medium text-gray-700 mb-2">
            Model
          </label>
          <select id="model" name="model" value={config.model} onChange={handleChange} className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-gray-500 focus:border-transparent bg-white transition-all duration-200">
            <option value="gpt-4">GPT-4</option>
            <option value="gpt-4-turbo">GPT-4o</option>
            <option value="gpt-4-turbo">GPT-4o-mini</option>
            <option value="gpt-3.5-turbo">GPT-3.5 Turbo</option>
          </select>
        </div>
        {/* <div>
          <label htmlFor="apiKey" className="block text-sm font-medium text-gray-700 mb-2">
            OpenAI API Key
          </label>
          <div className="relative">
            <input type={showApiKey ? 'text' : 'password'} id="apiKey" name="apiKey" value={config.apiKey} onChange={handleChange} placeholder="sk-..." className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-gray-500 focus:border-transparent bg-white transition-all duration-200 pr-10" />
            <button type="button" className="absolute inset-y-0 right-0 pr-3 flex items-center text-gray-500 hover:text-gray-700" onClick={() => setShowApiKey(!showApiKey)}>
              {showApiKey ? <EyeOffIcon size={18} /> : <EyeIcon size={18} />}
            </button>
          </div>
          <p className="mt-2 text-xs text-gray-500">
            Your API key is stored locally and never sent to our servers.
          </p>
        </div> */}
        <div className="pt-2">
          <label htmlFor="temperature" className="block text-sm font-medium text-gray-700 mb-2">
            Temperature:{' '}
            <span className="text-gray-700 font-semibold">
              {config.temperature}
            </span>
          </label>
          <input type="range" id="temperature" name="temperature" min="0" max="2" step="0.1" value={config.temperature} onChange={handleChange} className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-gray-700" />
          <div className="flex justify-between text-xs text-gray-500 mt-2 font-medium">
            <span className="bg-gray-100 px-2 py-1 rounded-md">Low</span>
            <span className="bg-gray-100 px-2 py-1 rounded-md">Medium</span>
            <span className="bg-gray-100 px-2 py-1 rounded-md">High</span>
          </div>
        </div>
        <div className="pt-2">
          <label htmlFor="maxTokens" className="block text-sm font-medium text-gray-700 mb-2">
            Max Tokens:{' '}
            <span className="text-gray-700 font-semibold">
              {config.maxTokens}
            </span>
          </label>
          <input type="range" id="maxTokens" name="maxTokens" min="256" max="4096" step="256" value={config.maxTokens} onChange={handleChange} className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-gray-700" />
          <div className="flex justify-between text-xs text-gray-500 mt-2 font-medium">
            <span className="bg-gray-100 px-2 py-1 rounded-md">Low</span>
            <span className="bg-gray-100 px-2 py-1 rounded-md">Medium</span>
            <span className="bg-gray-100 px-2 py-1 rounded-md">High</span>
          </div>
        </div>
        <div>
          <label htmlFor="basePrompt" className="block text-sm font-medium text-gray-700 mb-2">
            Base Prompt
          </label>
          <textarea id="basePrompt" name="basePrompt" value={config.basePrompt} onChange={handleChange} rows={3} placeholder="Describe desired model behavior (tone, style, etc.)" className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-gray-500 focus:border-transparent bg-white transition-all duration-200" />
          <p className="mt-2 text-xs text-gray-500">
            The base prompt sets the overall behavior of the AI model.
          </p>
        </div>
      </div>
    </div>;
};
export default ModelTab;