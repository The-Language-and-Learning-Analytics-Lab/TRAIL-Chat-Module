class PersonalityHandler {
    constructor(socketHandler, uiHandler) {
        this.socketHandler = socketHandler;
        this.uiHandler = uiHandler;
        this.behaviorMap = JSON.parse(document.getElementById('behaviorMap').textContent);
    }

    setupEventListeners() {
        document.querySelector('.edit-button').addEventListener('click', () => this.uiHandler.openModal());
        document.querySelector('.close-modal').addEventListener('click', () => this.uiHandler.closeModal());
        document.querySelector('.copy-button').addEventListener('click', () => this.uiHandler.copyShareLink());
        
        // Setup trait behavior toggles
        document.querySelectorAll('.toggle-behaviors').forEach(button => {
            button.addEventListener('click', (e) => {
                const trait = e.target.closest('[data-trait]').dataset.trait;
                this.toggleBehaviors(trait);
            });
        });

        // Setup trait description toggles
        document.querySelectorAll('.trait-select').forEach(select => {
            select.addEventListener('change', (e) => this.showTraitDescription(e.target));
        });

        // Setup form submission
        document.getElementById('personalityForm').addEventListener('submit', (e) => this.savePersonality(e));
    }

    toggleBehaviors(trait) {
        const container = document.getElementById(`behaviors-${trait}`);
        const button = document.querySelector(`[data-trait="${trait}"] .toggle-behaviors`);
        
        if (container.style.display === 'none') {
            if (container.children.length === 0) {
                this.loadBehaviors(trait, container);
            }
            container.style.display = 'block';
            button.textContent = 'Hide behaviors';
        } else {
            container.style.display = 'none';
            button.textContent = 'Show behaviors';
        }
    }

    loadBehaviors(trait, container) {
        try {
            const traitBehaviors = this.behaviorMap[trait];
            
            if (traitBehaviors) {
                for (const [subtrait, behaviors] of Object.entries(traitBehaviors)) {
                    const subtraitDiv = document.createElement('div');
                    subtraitDiv.className = 'subtrait-item';
                    
                    const subtraitName = document.createElement('div');
                    subtraitName.className = 'subtrait-name';
                    subtraitName.textContent = subtrait.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
                    
                    let level = 'medium';
                    const subcomponentItems = document.querySelectorAll(`[data-trait="${trait}"] .subcomponent-item`);
                    for (const item of subcomponentItems) {
                        const nameEl = item.querySelector('.subcomponent-name');
                        if (nameEl && nameEl.textContent.toLowerCase().includes(subtrait.replace('_', ' '))) {
                            const levelEl = item.querySelector('.trait-level-category');
                            if (levelEl) {
                                level = levelEl.textContent.trim().toLowerCase();
                                break;
                            }
                        }
                    }
                    
                    if (level === 'medium' && !subcomponentItems.length) {
                        const levelEl = document.querySelector(`[data-trait="${trait}"] .trait-level-category`);
                        if (levelEl) {
                            level = levelEl.textContent.trim().toLowerCase();
                        }
                    }
                    
                    const behaviorText = document.createElement('div');
                    behaviorText.className = 'subtrait-behavior';
                    
                    if (behaviors && behaviors[level]) {
                        behaviorText.textContent = behaviors[level];
                    } else {
                        behaviorText.textContent = 'No specific behavior defined for this level.';
                    }
                    
                    subtraitDiv.appendChild(subtraitName);
                    subtraitDiv.appendChild(behaviorText);
                    container.appendChild(subtraitDiv);
                }
            } else {
                container.textContent = 'No specific behaviors defined for this trait.';
            }
        } catch (error) {
            console.error('Error loading behaviors:', error);
            container.textContent = 'Error loading behaviors.';
        }
    }

    showTraitDescription(select) {
        const id = select.name.replace('trait_', '').replace(/_/g, '_');
        const level = select.value;
        
        document.querySelectorAll(`[id^="desc-${id}-"]`).forEach(el => {
            el.style.display = 'none';
        });
        
        const descElement = document.getElementById(`desc-${id}-${level}`);
        if (descElement) {
            descElement.style.display = 'block';
        }
    }

    savePersonality(event) {
        event.preventDefault();
        
        this.uiHandler.showLoadingOverlay();
        
        const form = event.target;
        const formData = new FormData(form);
        const personality = {
            name: formData.get('name'),
            description: formData.get('description'),
            traits: {},
            response_characteristics: {
                response_length: formData.get('response_length')
            },
            communication_style: formData.get('communication_style') || 'standard'
        };
        
        const traitSubcomponents = {};
        
        for (const [key, value] of formData.entries()) {
            if (key.startsWith('trait_')) {
                const parts = key.split('_');
                if (parts.length >= 3) {
                    const mainTrait = parts[1];
                    const mainTraitPart2 = parts.length > 3 ? parts[2] : '';
                    
                    let traitName;
                    if (mainTraitPart2) {
                        traitName = `${mainTrait}_${mainTraitPart2}`;
                    } else {
                        traitName = mainTrait;
                    }
                    
                    let subcomponentParts;
                    if (mainTraitPart2) {
                        subcomponentParts = parts.slice(3);
                    } else {
                        subcomponentParts = parts.slice(2);
                    }
                    
                    const subcomponentName = subcomponentParts.join('_');
                    
                    if (!traitSubcomponents[traitName]) {
                        traitSubcomponents[traitName] = {};
                    }
                    
                    traitSubcomponents[traitName][subcomponentName] = value;
                }
            }
        }
        
        personality.traits = traitSubcomponents;
        
        this.socketHandler.updatePersonality(personality);
        
        setTimeout(() => {
            if (this.uiHandler.loadingOverlay.style.display === 'flex') {
                this.uiHandler.hideLoadingOverlay();
                this.uiHandler.closeModal();
                alert('The update is taking longer than expected. The changes may still be applied.');
            }
        }, 10000);
    }
}

export default PersonalityHandler; 