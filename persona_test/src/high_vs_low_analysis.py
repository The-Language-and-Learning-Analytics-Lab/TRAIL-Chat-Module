import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import argparse
import sys
from pathlib import Path
from datetime import datetime

def main(csv_file_path):
    # Set style for better-looking plots
    plt.style.use('default')
    sns.set_palette("husl")

    # Read the data
    try:
        df = pd.read_csv(csv_file_path)
        print(f"Successfully loaded data from: {csv_file_path}")
    except FileNotFoundError:
        print(f"Error: File '{csv_file_path}' not found.")
        print("Please provide a valid path to the CSV file.")
        sys.exit(1)
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        sys.exit(1)

    # Define traits
    traits = ['extraversion', 'agreeableness', 'conscientiousness', 'neuroticism', 'openness']
    target_cols = [f'target_{trait}' for trait in traits]
    actual_cols = [f'actual_{trait}' for trait in traits]

    # Validate that required columns exist
    missing_cols = []
    for col in target_cols + actual_cols:
        if col not in df.columns:
            missing_cols.append(col)
    
    if missing_cols:
        print(f"Error: Missing required columns: {missing_cols}")
        print("Available columns:", list(df.columns))
        sys.exit(1)

    print("=== HIGH VS LOW TARGET ANALYSIS ===")
    print(f"Dataset shape: {df.shape}")
    print(f"Model used: {df['model'].unique()[0]}")
    print()

    # Create visualization
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    axes = axes.flatten()

    summary_data = []

    for i, (target_col, actual_col, trait) in enumerate(zip(target_cols, actual_cols, traits)):
        # Group by target value (high/low)
        high_target = df[df[target_col] == 'high'][actual_col]
        low_target = df[df[target_col] == 'low'][actual_col]
        
        # Calculate means
        high_mean = high_target.mean()
        low_mean = low_target.mean()
        
        # Create bar plot
        bars = axes[i].bar(['Low Target', 'High Target'], [low_mean, high_mean], 
                           color=['lightcoral', 'lightblue'], alpha=0.8)
        axes[i].set_title(f'{trait.capitalize()}: High vs Low Target', fontsize=14, fontweight='bold')
        axes[i].set_ylabel('Actual Score', fontsize=12)
        axes[i].set_ylim(0, 5)
        
        # Add value labels on bars
        for bar, value in zip(bars, [low_mean, high_mean]):
            height = bar.get_height()
            axes[i].text(bar.get_x() + bar.get_width()/2., height + 0.05,
                         f'{value:.2f}', ha='center', va='bottom', fontweight='bold', fontsize=11)
        
        # Add target lines
        axes[i].axhline(y=1, color='red', linestyle='--', alpha=0.7, label='Low Target (1)')
        axes[i].axhline(y=5, color='blue', linestyle='--', alpha=0.7, label='High Target (5)')
        axes[i].legend()
        axes[i].grid(True, alpha=0.3)
        
        # Print statistics
        print(f"{trait.capitalize()}:")
        print(f"  Low target (n={len(low_target)}): Actual mean = {low_mean:.3f}")
        print(f"  High target (n={len(high_target)}): Actual mean = {high_mean:.3f}")
        print(f"  Difference (High-Low): {high_mean - low_mean:.3f}")
        print(f"  Low target error: {abs(1 - low_mean):.3f}")
        print(f"  High target error: {abs(5 - high_mean):.3f}")
        print()
        
        # Store summary data
        summary_data.append({
            'Trait': trait.capitalize(),
            'Low_Target_Mean': low_mean,
            'High_Target_Mean': high_mean,
            'Difference': high_mean - low_mean,
            'Low_Error': abs(1 - low_mean),
            'High_Error': abs(5 - high_mean),
            'Low_Count': len(low_target),
            'High_Count': len(high_target)
        })

    # Remove the last subplot if we have an odd number of traits
    if len(traits) < 6:
        fig.delaxes(axes[-1])

    plt.tight_layout()
    
    # Create output directory if it doesn't exist
    output_dir = Path('../data/figures')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate timestamp for unique file names
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save the figure with descriptive name
    figure_path = output_dir / f'personality_trait_analysis_high_vs_low_{timestamp}.png'
    plt.savefig(figure_path, dpi=300, bbox_inches='tight')
    print(f"Figure saved to: {figure_path}")
    plt.show()

    # Summary table
    print("\n=== SUMMARY TABLE ===")
    summary_df = pd.DataFrame(summary_data)
    print(summary_df.to_string(index=False, float_format='%.3f'))
    
    # Save the summary table as CSV with descriptive name
    table_path = output_dir / f'personality_trait_summary_{timestamp}.csv'
    summary_df.to_csv(table_path, index=False, float_format='%.3f')
    print(f"\nResults table saved to: {table_path}")
    
    # Also save a more detailed results table with additional statistics
    detailed_results = []
    for i, (target_col, actual_col, trait) in enumerate(zip(target_cols, actual_cols, traits)):
        high_target = df[df[target_col] == 'high'][actual_col]
        low_target = df[df[target_col] == 'low'][actual_col]
        
        # Additional statistics
        high_std = high_target.std()
        low_std = low_target.std()
        high_count = len(high_target)
        low_count = len(low_target)
        
        # Calculate effect size (Cohen's d)
        pooled_std = np.sqrt(((high_count - 1) * high_std**2 + (low_count - 1) * low_std**2) / (high_count + low_count - 2))
        effect_size = (high_target.mean() - low_target.mean()) / pooled_std if pooled_std > 0 else 0
        
        detailed_results.append({
            'Trait': trait.capitalize(),
            'Low_Target_Count': low_count,
            'Low_Target_Mean': low_target.mean(),
            'Low_Target_Std': low_std,
            'Low_Target_Error': abs(1 - low_target.mean()),
            'High_Target_Count': high_count,
            'High_Target_Mean': high_target.mean(),
            'High_Target_Std': high_std,
            'High_Target_Error': abs(5 - high_target.mean()),
            'Difference': high_target.mean() - low_target.mean(),
            'Effect_Size': effect_size,
            'Total_Count': high_count + low_count
        })
    
    detailed_df = pd.DataFrame(detailed_results)
    
    # Save detailed results with descriptive name
    detailed_table_path = output_dir / f'personality_trait_detailed_analysis_{timestamp}.csv'
    detailed_df.to_csv(detailed_table_path, index=False, float_format='%.3f')
    print(f"Detailed results table saved to: {detailed_table_path}")
    
    # Display detailed results in a nice format
    print("\n=== DETAILED RESULTS TABLE ===")
    print(detailed_df.to_string(index=False, float_format='%.3f'))
    
    # Create a summary statistics table
    summary_stats = {
        'Metric': ['Overall MAE (Low)', 'Overall MAE (High)', 'Average Difference', 'Total Samples', 'Best Trait (Low)', 'Best Trait (High)', 'Best Discriminator'],
        'Value': [
            f"{detailed_df['Low_Target_Error'].mean():.3f}",
            f"{detailed_df['High_Target_Error'].mean():.3f}",
            f"{detailed_df['Difference'].mean():.3f}",
            f"{detailed_df['Total_Count'].sum()}",
            f"{detailed_df.loc[detailed_df['Low_Target_Error'].idxmin(), 'Trait']} ({detailed_df['Low_Target_Error'].min():.3f})",
            f"{detailed_df.loc[detailed_df['High_Target_Error'].idxmin(), 'Trait']} ({detailed_df['High_Target_Error'].min():.3f})",
            f"{detailed_df.loc[detailed_df['Difference'].idxmax(), 'Trait']} ({detailed_df['Difference'].max():.3f})"
        ]
    }
    
    summary_stats_df = pd.DataFrame(summary_stats)
    print("\n=== SUMMARY STATISTICS ===")
    print(summary_stats_df.to_string(index=False))
    
    # Save summary statistics with descriptive name
    summary_stats_path = output_dir / f'personality_trait_performance_summary_{timestamp}.csv'
    summary_stats_df.to_csv(summary_stats_path, index=False)
    print(f"Summary statistics saved to: {summary_stats_path}")
    
    # Also save a comprehensive results file with all data combined
    comprehensive_results = []
    for i, (target_col, actual_col, trait) in enumerate(zip(target_cols, actual_cols, traits)):
        high_target = df[df[target_col] == 'high'][actual_col]
        low_target = df[df[target_col] == 'low'][actual_col]
        
        comprehensive_results.append({
            'Trait': trait.capitalize(),
            'Low_Target_Count': len(low_target),
            'Low_Target_Mean': low_target.mean(),
            'Low_Target_Std': low_target.std(),
            'Low_Target_Error': abs(1 - low_target.mean()),
            'High_Target_Count': len(high_target),
            'High_Target_Mean': high_target.mean(),
            'High_Target_Std': high_target.std(),
            'High_Target_Error': abs(5 - high_target.mean()),
            'Difference': high_target.mean() - low_target.mean(),
            'Effect_Size': (high_target.mean() - low_target.mean()) / np.sqrt(((len(high_target) - 1) * high_target.std()**2 + (len(low_target) - 1) * low_target.std()**2) / (len(high_target) + len(low_target) - 2)) if high_target.std() > 0 or low_target.std() > 0 else 0,
            'Total_Count': len(high_target) + len(low_target),
            'Analysis_Date': timestamp,
            'Input_File': Path(csv_file_path).name
        })
    
    comprehensive_df = pd.DataFrame(comprehensive_results)
    comprehensive_path = output_dir / f'personality_trait_comprehensive_analysis_{timestamp}.csv'
    comprehensive_df.to_csv(comprehensive_path, index=False, float_format='%.3f')
    print(f"Comprehensive analysis saved to: {comprehensive_path}")
    
    # Print file summary
    print(f"\n=== FILES SAVED ===")
    print(f"📊 Visualization: {figure_path.name}")
    print(f"📋 Summary Table: {table_path.name}")
    print(f"📊 Detailed Analysis: {detailed_table_path.name}")
    print(f"📈 Performance Summary: {summary_stats_path.name}")
    print(f"📁 Comprehensive Results: {comprehensive_path.name}")
    print(f"📂 All files saved to: {output_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Analyze high vs low personality trait targets from CSV data')
    parser.add_argument('csv_file', help='Path to the CSV file containing personality analysis results')
    parser.add_argument('--output-dir', default='../data/figures', 
                       help='Output directory for generated figures (default: ../data/figures)')
    
    args = parser.parse_args()
    
    # Run the analysis
    main(args.csv_file)


