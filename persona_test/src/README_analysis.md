# Personality Analysis Scripts

This directory contains **simple, self-contained scripts** for analyzing personality data from the TRAIL Chat Module.

## Scripts

### 1. `high_vs_low_analysis.py`
**Purpose**: Focused analysis comparing high vs low target values for each personality trait.

**Features**:
- Bar charts showing actual scores for low vs high targets
- Statistical analysis of prediction errors
- Summary table with key metrics
- Saves visualization to `../data/figures/high_vs_low_analysis.png`

**Usage**:
```bash
cd persona_test/src
python3 high_vs_low_analysis.py
```

### 2. `personality_analysis_visualizations.py`
**Purpose**: Comprehensive visualization suite for personality analysis data.

**Features**:
- 9 different visualization types including:
  - Target vs Actual comparison
  - Correlation heatmap
  - Distribution plots
  - Error analysis
  - Radar chart
  - Model performance metrics
  - Personality combinations analysis
- Saves visualization to `../data/figures/personality_analysis_visualizations.png`

**Usage**:
```bash
cd persona_test/src
python3 personality_analysis_visualizations.py
```

### 3. `test_simplified.py`
**Purpose**: Simple test script for basic functionality testing.

**Usage**:
```bash
cd persona_test/src
python3 test_simplified.py
```

## Data Structure

The scripts expect the following directory structure:
```
persona_test/
├── src/                           # Scripts (this directory)
├── data/
│   ├── results/                   # CSV data files
│   └── figures/                   # Generated visualizations
└── README.md
```

## Requirements

- Python 3.x
- pandas
- matplotlib
- seaborn
- numpy

## Output

All visualizations are automatically saved to the `../data/figures/` directory with descriptive filenames.

## Notes

- **Simple & Self-Contained**: These scripts are designed to be simple and independent
- Scripts use relative paths (`../data/`) to access data and save outputs
- Run scripts from the `src/` directory to ensure proper path resolution
- The analysis is based on Big Five personality traits: Extraversion, Agreeableness, Conscientiousness, Neuroticism, and Openness

## What This Is NOT

This is **NOT** the full personality analysis application. These are simple analysis scripts for:
- Data visualization
- Statistical analysis
- Quick insights from existing data

For the full personality analysis application, see the main app directory.
