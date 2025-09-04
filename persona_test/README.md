# Personality Analysis Tool

This directory contains the personality analysis tool that tests AI models with different Big Five personality combinations using the BFI (Big Five Inventory) survey.

## Directory Structure

```
persona_test/
├── README.md                           # This file
├── src/
│   ├── personality_analysis.py         # Main analysis script
│   ├── test_personality_analysis.py    # Test script
│   └── app/
│       ├── __init__.py                 # App package
│       ├── models/
│       │   ├── __init__.py             # Models package
│       │   └── bfi_models.py           # BFI survey and scoring models
│       └── services/
│           ├── __init__.py             # Services package
│           ├── personality_generator.py # Personality combination generator
│           └── ai_personality_tester.py # AI testing service
└── data/
    ├── survey/
    │   └── BFI.txt                     # Original BFI survey questions
    ├── results/                        # Analysis results (CSV files)
    └── src/                            # Source data
```

## Features

### 0. Self-Contained Structure
- All code is contained within the `persona_test/src/` directory
- No dependencies on external app modules
- Can be run independently from any location

### 1. Personality Generation
- Generates all 32 possible Big Five personality combinations (2^5 = 32)
- Each trait can be "high" or "low"
- Creates simple zero-shot prompts with collaboration context
- Uses direct personality trait statements (e.g., "high extraversion, low agreeableness")

### 2. BFI Survey Implementation
- 44-item BFI survey based on the actual BFI.txt file
- Proper forward/reverse scoring according to R syntax
- Supports all Big Five traits: Extraversion, Agreeableness, Conscientiousness, Neuroticism, Openness

### 3. AI Testing
- Tests AI models (currently OpenAI GPT-4) with simple personality prompts
- Uses collaborative team setting context with direct personality trait statements
- Administers the complete BFI survey
- Parses and scores AI responses

### 4. Results Storage
- Saves all results to CSV files in `data/results/`
- Includes target vs actual personality scores
- Stores individual question responses and raw AI responses

## Usage

### Prerequisites
1. Set up your OpenAI API key in the `.env` file:
   ```
   OPENAI_API_KEY=your-api-key-here
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Running Tests

1. **Test basic functionality** (no API calls):
   ```bash
   python persona_test/src/test_personality_analysis.py
   ```

2. **Test single personality combination** (saves result to CSV):
   ```bash
   python persona_test/src/personality_analysis.py --test-single
   ```

3. **Run full analysis** (all 32 combinations, saves results to CSV):
   ```bash
   python persona_test/src/personality_analysis.py --run-all
   ```

## Output

The tool generates CSV files in `persona_test/data/results/` with the following naming convention:

- **Single test**: `single_test_result_YYYYMMDD_HHMMSS.csv`
- **Full analysis**: `personality_analysis_results_YYYYMMDD_HHMMSS.csv`

Each CSV file contains the following columns:

- `personality_name`: Name of the personality combination
- `model`: AI model used (e.g., "gpt-4")
- `personality_prompt`: The zero-shot prompt used
- `target_*`: Target personality traits (high/low)
- `actual_*`: Actual BFI scores calculated from AI responses
- `BFI1` through `BFI44`: Individual question responses
- `raw_response`: Raw AI response text
- `error`: Error message if test failed

## Example Results

A successful test might show:
- **Target**: High extraversion, Low agreeableness, High conscientiousness, Low neuroticism, High openness
- **Prompt**: "You are working in a collaborative team setting with other peers. You have the following personality: high extraversion, low agreeableness, high conscientiousness, low neuroticism, high openness."
- **Actual Scores**: 
  - Extraversion: 4.86 (high ✓)
  - Agreeableness: 2.0 (low ✓)
  - Conscientiousness: 4.56 (high ✓)
  - Neuroticism: 1.63 (low ✓)
  - Openness: 4.82 (high ✓)

## Research Applications

This tool enables research on:
- **AI Personality Consistency**: How well AI models maintain consistent personalities
- **Prompt Engineering**: Effectiveness of zero-shot personality instructions
- **Big Five Validation**: Testing personality theory in AI systems
- **Model Comparison**: Performance differences between AI models

## Files

- `src/personality_analysis.py`: Main script for running personality analysis
- `src/test_personality_analysis.py`: Test script for verifying functionality
- `src/app/models/bfi_models.py`: BFI survey and scoring implementation
- `src/app/services/personality_generator.py`: Personality combination generator
- `src/app/services/ai_personality_tester.py`: AI testing service
- `data/survey/BFI.txt`: Original BFI survey questions
- `data/results/`: Directory where CSV results are saved

## Notes

- The tool uses the exact BFI questions from `BFI.txt`
- Scoring follows the R syntax you provided for forward/reverse scoring
- Results are automatically saved with timestamps
- The tool handles errors gracefully and continues with remaining combinations
