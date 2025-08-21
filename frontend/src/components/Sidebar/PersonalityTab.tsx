import React from 'react';

const PersonalityTab = ({ config, setConfig }) => {
  const PRESET_TO_TRAITS = {
    inclusive: {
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
    },
    collaborative: {
      emotional_stability: { adjustment: "medium", self_esteem: "medium" },
      extraversion: {
        dominance: "medium",
        affiliation: "high",
        social_perceptiveness: "high",
        expressivity: "medium"
      },
      openness: { flexibility: "medium" },
      agreeableness: { trust: "high", cooperation: "high" },
      conscientiousness: { dependability: "high", achievement: "medium" }
    },
    toxic: {
      emotional_stability: { adjustment: "low", self_esteem: "low" },
      extraversion: {
        dominance: "high",
        affiliation: "low",
        social_perceptiveness: "low",
        expressivity: "high"
      },
      openness: { flexibility: "low" },
      agreeableness: { trust: "low", cooperation: "low" },
      conscientiousness: { dependability: "low", achievement: "low" }
    },
    leader: {
      emotional_stability: { adjustment: "high", self_esteem: "high" },
      extraversion: {
        dominance: "high",
        affiliation: "medium",
        social_perceptiveness: "high",
        expressivity: "high"
      },
      openness: { flexibility: "medium" },
      agreeableness: { trust: "medium", cooperation: "medium" },
      conscientiousness: { dependability: "high", achievement: "high" }
    },
    creative: {
      emotional_stability: { adjustment: "medium", self_esteem: "medium" },
      extraversion: {
        dominance: "medium",
        affiliation: "medium",
        social_perceptiveness: "medium",
        expressivity: "high"
      },
      openness: { flexibility: "high" },
      agreeableness: { trust: "medium", cooperation: "medium" },
      conscientiousness: { dependability: "medium", achievement: "medium" }
    },
    passive: {
      emotional_stability: { adjustment: "medium", self_esteem: "low" },
      extraversion: {
        dominance: "low",
        affiliation: "low",
        social_perceptiveness: "medium",
        expressivity: "low"
      },
      openness: { flexibility: "low" },
      agreeableness: { trust: "medium", cooperation: "high" },
      conscientiousness: { dependability: "medium", achievement: "low" }
    }
  };

  const presets = [
    { id: 'inclusive', name: 'Inclusive' },
    { id: 'collaborative', name: 'Collaborative' },
    { id: 'toxic', name: 'Toxic' },
    { id: 'leader', name: 'Leader' },
    { id: 'creative', name: 'Creative' },
    { id: 'passive', name: 'Passive' },
    { id: 'custom', name: 'Custom' }
  ];

  const descriptions = {
    inclusive: 'Encourages openness and understanding, ensuring responses consider diverse perspectives.',
    collaborative: 'Focuses on teamwork and cooperation, providing responses that support group efforts.',
    toxic: 'Emphasizes sarcasm, criticism, or harsh tones; not suitable for constructive interactions.',
    leader: 'Adopts an authoritative and confident tone, guiding and influencing the conversation.',
    creative: 'Prioritizes imagination and innovation, offering unique and original ideas.',
    passive: 'Uses a subdued, non-confrontational tone, minimizing assertiveness in responses.',
    custom: 'Your personalized configuration, allowing you to define specific traits and behaviors.'
  };


  const toneOptions = [
    { id: 'Neutral', name: 'Neutral' },
    { id: 'Formal', name: 'Formal' },
    { id: 'Casual', name: 'Casual' },
    { id: 'Encouraging', name: 'Encouraging' },
    { id: 'Direct', name: 'Direct' },
    { id: 'Witty', name: 'Witty' }
  ];

  const verbosityOptions = [
    { id: 'Brief', name: 'Brief' },
    { id: 'Compact', name: 'Compact' },
    { id: 'Detailed', name: 'Detailed' },
    { id: 'Verbose', name: 'Verbose' }
  ];

  const traitLevels = ["low", "medium", "high"];

  const handlePresetChange = (e) => {
    const preset = e.target.value;
    let newConfig = { ...config, preset };

    if (preset in PRESET_TO_TRAITS) {
      newConfig = {
        ...newConfig,
        individual_traits: PRESET_TO_TRAITS[preset]
      };
    } else if (preset === 'custom') {
      // Keep current traits for custom
    } else {
      // fallback: balanced or other
      newConfig = {
        ...newConfig,
        individual_traits: config.individual_traits
      };
    }

    setConfig(newConfig);
  };


  const getTraitLabel = (value) => {
    if (value === "low") return "Low";
    if (value === "medium") return "Medium";
    return "High";
  };

  const isCustom = config.preset === 'custom';

  return (
    <div className="space-y-8">
      <h2 className="text-lg font-medium text-gray-800">Personality Settings</h2>

      <div className="space-y-6">
        {/* Preset Dropdown */}
        <div>
          <label htmlFor="preset" className="block text-sm font-medium text-gray-700 mb-2">
            Personality Preset
          </label>
          <select
            id="preset"
            name="preset"
            value={config.preset}
            onChange={handlePresetChange}
            className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-gray-500 focus:border-transparent bg-white transition-all duration-200"
          >
            {presets.map(p => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <p className="mt-2 text-xs text-gray-500">{descriptions[config.preset]}</p>
        </div>

        {/* Hint for custom preset */}
        <div>
          <p className="text-xs text-gray-500 mb-2">
            <span className="font-semibold">Note:</span> Tone, verbosity, and trait customization are only enabled for the <span className="font-semibold">Custom</span> preset.
          </p>
        </div>

        {/* Editable section: Tone, Verbosity, Traits */}
        <div
          className={
            isCustom
              ? ""
              : "bg-gray-100 opacity-60 pointer-events-none rounded-lg p-2"
          }
        >
          {/* Tone Dropdown */}
          <div>
            <label htmlFor="tone" className="block text-sm font-medium text-gray-700 mb-2">
              Tone
            </label>
            <select
              id="tone"
              name="tone"
              value={config.tone || 'Neutral'}
              onChange={e => setConfig({ ...config, tone: e.target.value })}
              className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-gray-500 focus:border-transparent bg-white transition-all duration-200"
              disabled={config.preset !== 'custom'}
            >
              {toneOptions.map(option => (
                <option key={option.id} value={option.id}>{option.name}</option>
              ))}
            </select>
          </div>

          {/* Verbosity Dropdown */}
          <div>
            <label htmlFor="verbosity" className="block text-sm font-medium text-gray-700 mb-2">
              Verbosity
            </label>
            <select
              id="verbosity"
              name="verbosity"
              value={config.verbosity || 'Brief'}
              onChange={e => setConfig({ ...config, verbosity: e.target.value })}
              className="w-full px-4 py-3 border border-gray-200 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-gray-500 focus:border-transparent bg-white transition-all duration-200"
              disabled={config.preset !== 'custom'}
            >
              {verbosityOptions.map(option => (
                <option key={option.id} value={option.id}>{option.name}</option>
              ))}
            </select>
          </div>

          {/* Individual Traits */}
          <div className="pt-4">
            <h3 className="text-sm font-medium text-gray-700 mb-5">Individual Traits</h3>
            <div className="space-y-6">
              {Object.entries(config.individual_traits).map(([category, subTraits]) => (
                <div key={category} className="mb-4">
                  <h4 className="text-sm font-medium text-gray-600 capitalize mb-3">{category.replace('_', ' ')}</h4>
                  <div className="space-y-4">
                    {Object.entries(subTraits).map(([trait, value]) => (
                      <div key={trait}>
                        <div className="flex justify-between items-center mb-2">
                          <label htmlFor={`${category}_${trait}`} className="text-sm font-medium text-gray-700 capitalize">
                            {trait.replace('_', ' ')}
                          </label>
                          <span className="text-sm py-1 px-3 bg-gray-100 rounded-full text-gray-700 font-medium">
                            {getTraitLabel(value)}
                          </span>
                        </div>
                        <input
                          type="range"
                          min={0}
                          max={2}
                          step={1}
                          value={traitLevels.indexOf(value)}
                          onChange={e => {
                            const newValue = traitLevels[parseInt(e.target.value)];
                            setConfig(prev => ({
                              ...prev,
                              individual_traits: {
                                ...prev.individual_traits,
                                [category]: {
                                  ...prev.individual_traits[category],
                                  [trait]: newValue
                            }
                          }
                        }));
                      }}
                          className="w-full"
                          disabled={config.preset !== 'custom'}
                        />
                        <div className="flex justify-between text-xs text-gray-400 mt-1">
                          <span>Low</span>
                          <span>Medium</span>
                          <span>High</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PersonalityTab;
