# Conversation Simulation System

This directory contains a simulation system that can replay conversations from CSV files and insert AI responses at specified points. The system is designed to test and evaluate AI behavior in team conversation scenarios.

## Overview

The simulation system allows you to:
- Load conversation data from CSV files
- Insert AI responses at specific points in the conversation
- Configure different AI personalities and behaviors
- Generate augmented conversations with AI responses
- Analyze simulation results and statistics

## Files

### Core Components

- **`simulation_pipeline.py`** - Main simulation pipeline that inherits from BasePipeline
- **`run_simulation.py`** - Command-line script for running simulations
- **`demo_simulation.py`** - Demo script that works without full app dependencies
- **`conversation_converter.py`** - Utility for converting different conversation formats to CSV
- **`config.py`** - Configuration file with predefined personalities and scenarios

### Sample Data

- **`sample_conversation.csv`** - Sample conversation data for testing
- **`demo_output/`** - Directory containing demo simulation results

## Quick Start

### 1. Run the Demo

The easiest way to test the system is with the demo script:

```bash
cd simulation
python3 demo_simulation.py
```

This will:
- Load the sample conversation
- Run three different simulation scenarios
- Save results to `demo_output/`
- Show example AI responses

### 2. Create Sample Data

To create a sample conversation CSV:

```bash
python3 run_simulation.py --create-sample --sample-output my_conversation.csv
```

### 3. Run a Full Simulation

```bash
python3 run_simulation.py --input my_conversation.csv --output results/
```

## CSV Format

The simulation expects CSV files with the following columns:

```csv
timestamp,user_id,user_name,content,role
1704067200,user1,Alice,"Hi team! Let's discuss the project.",user
1704067260,user2,Bob,"Great idea! I have some thoughts.",user
```

### Required Columns:
- `timestamp` - Unix timestamp (float)
- `user_id` - Unique identifier for the user
- `user_name` - Display name for the user
- `content` - Message content
- `role` - Either "user" or "assistant"

## Configuration

### Personalities

The system supports different AI personalities defined in `config.py`:

- **collaborative_teammate** - Supportive and cooperative
- **analytical_leader** - Logical and systematic
- **supportive_facilitator** - Patient and encouraging
- **creative_innovator** - Imaginative and innovative

### Tasks

Different conversation contexts:

- **team_brainstorming** - Creative idea generation
- **project_planning** - Structured project planning
- **problem_solving** - Systematic problem analysis
- **decision_making** - Facilitating decisions

## Usage Examples

### Basic Simulation

```python
from simulation_pipeline import SimulationPipeline
from models.web_config import WebBotConfig

# Create configuration
config = WebBotConfig(
    openai_api_key="your-api-key",
    chatgpt_model="gpt-4"
)

# Initialize pipeline
pipeline = SimulationPipeline(config=config)

# Load conversation
conversation = pipeline.load_conversation_from_csv("conversation.csv")

# Run simulation
augmented = pipeline.simulate_conversation(conversation)

# Save results
pipeline.save_simulation_results("results.csv", augmented)
```

### Selective AI Responses

```python
# AI responds only after specific messages
ai_points = [1, 3, 5]  # After messages 1, 3, and 5
augmented = pipeline.simulate_conversation(conversation, ai_insertion_points=ai_points)
```

### Custom Personality

```python
from services.personality import Personality

custom_personality = Personality(
    name="Custom",
    traits={
        'assertiveness': 0.8,
        'empathy': 0.6,
        'analytical': 0.7
    }
)

pipeline = SimulationPipeline(config=config, personality=custom_personality)
```

## Command Line Interface

### Basic Usage

```bash
# Run simulation with default settings
python3 run_simulation.py --input conversation.csv --output results/

# Use specific personality
python3 run_simulation.py --input conversation.csv --personality app/config/personalities/collaborative_teammate.csv

# AI responds only at specific points
python3 run_simulation.py --input conversation.csv --ai-points "0,2,4,6"

# Custom task description
python3 run_simulation.py --input conversation.csv --task "You are a project manager helping with planning."
```

### Convert Other Formats

```bash
# Convert JSON to CSV
python3 conversation_converter.py conversation.json conversation.csv --format json

# Convert Slack export
python3 conversation_converter.py slack_export.json conversation.csv --format slack

# Auto-detect format
python3 conversation_converter.py conversation.txt conversation.csv --format auto
```

## Output

The simulation generates:

1. **Augmented Conversation CSV** - Original conversation with AI responses inserted
2. **Simulation Summary JSON** - Statistics and analysis of the simulation
3. **Console Logs** - Detailed information about the simulation process

### Example Output

```csv
timestamp,user_id,user_name,content,role,is_ai_response
1704067200,user1,Alice,Hi team! Let's discuss the project.,user,False
1704067200.001,assistant,AI Assistant,That's a great idea! What aspects would you like to focus on?,assistant,True
1704067260,user2,Bob,I think we should start with the timeline.,user,False
```

## Architecture

The simulation system inherits from the main `BasePipeline` class, ensuring consistency with the production system while providing simplified functionality for simulation purposes.

### Key Components:

1. **SimulationPipeline** - Main simulation class inheriting from BasePipeline
2. **Personality System** - Configurable AI personality traits
3. **Response Generation** - AI response generation based on context
4. **Action Management** - Decision logic for when to respond
5. **Data Conversion** - Utilities for different conversation formats

## Testing

Run the test suite:

```bash
python3 test_simulation.py
```

This will test:
- Basic simulation functionality
- Selective response insertion
- Custom personality configurations
- Error handling

## Dependencies

- Python 3.7+
- OpenAI API key (for real AI responses)
- Standard library modules (csv, json, logging, etc.)

## Environment Variables

Set the following environment variables:

```bash
export OPENAI_API_KEY="your-openai-api-key"
export OPEN_AI_MODEL="gpt-4"  # Optional, defaults to gpt-4
```

## Troubleshooting

### Common Issues

1. **Import Errors** - Ensure the app directory is in the Python path
2. **API Key Missing** - Set the OPENAI_API_KEY environment variable
3. **CSV Format Issues** - Check that your CSV has the required columns
4. **Permission Errors** - Ensure write permissions for output directories

### Debug Mode

Run with verbose logging:

```bash
python3 run_simulation.py --input conversation.csv --verbose
```

## Contributing

When adding new features:

1. Maintain compatibility with BasePipeline
2. Add tests for new functionality
3. Update documentation
4. Follow the existing code style

## License

This simulation system is part of the TRAIL-Chat-Module project.
