import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path

# Set style for better-looking plots
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

# Read the data
df = pd.read_csv('../data/results/personality_analysis_results_20250828_181131.csv')

# Create a figure with multiple subplots
fig = plt.figure(figsize=(20, 16))

# 1. Target vs Actual Personality Traits Comparison
ax1 = plt.subplot(3, 3, 1)
traits = ['extraversion', 'agreeableness', 'conscientiousness', 'neuroticism', 'openness']
target_cols = [f'target_{trait}' for trait in traits]
actual_cols = [f'actual_{trait}' for trait in traits]

# Calculate means for target and actual
target_means = [df[col].map({'high': 5, 'low': 1}).mean() for col in target_cols]
actual_means = [df[col].mean() for col in actual_cols]

x = np.arange(len(traits))
width = 0.35

ax1.bar(x - width/2, target_means, width, label='Target', alpha=0.8, color='skyblue')
ax1.bar(x + width/2, actual_means, width, label='Actual', alpha=0.8, color='lightcoral')
ax1.set_xlabel('Personality Traits')
ax1.set_ylabel('Score')
ax1.set_title('Target vs Actual Personality Traits')
ax1.set_xticks(x)
ax1.set_xticklabels([t.capitalize() for t in traits], rotation=45)
ax1.legend()
ax1.grid(True, alpha=0.3)

# 2. Correlation Heatmap of Actual Traits
ax2 = plt.subplot(3, 3, 2)
correlation_matrix = df[actual_cols].corr()
sns.heatmap(correlation_matrix, annot=True, cmap='coolwarm', center=0, 
            square=True, ax=ax2, cbar_kws={'shrink': 0.8})
ax2.set_title('Correlation Matrix of Actual Personality Traits')

# 3. Distribution of Actual Personality Scores
ax3 = plt.subplot(3, 3, 3)
df[actual_cols].boxplot(ax=ax3)
ax3.set_title('Distribution of Actual Personality Scores')
ax3.set_ylabel('Score')
ax3.set_xticklabels([t.capitalize() for t in traits], rotation=45)

# 4. Error Analysis (Target - Actual)
ax4 = plt.subplot(3, 3, 4)
errors = []
for target_col, actual_col in zip(target_cols, actual_cols):
    target_numeric = df[target_col].map({'high': 5, 'low': 1})
    error = target_numeric - df[actual_col]
    errors.append(error)

error_df = pd.DataFrame(errors).T
error_df.columns = [t.capitalize() for t in traits]
error_df.boxplot(ax=ax4)
ax4.set_title('Error Distribution (Target - Actual)')
ax4.set_ylabel('Error')
ax4.axhline(y=0, color='red', linestyle='--', alpha=0.7)
ax4.grid(True, alpha=0.3)

# 5. Personality Profile Radar Chart
ax5 = plt.subplot(3, 3, 5, projection='polar')
angles = np.linspace(0, 2 * np.pi, len(traits), endpoint=False).tolist()
angles += angles[:1]  # Complete the circle

# Plot average actual scores
actual_avg = actual_means + [actual_means[0]]  # Complete the circle
ax5.plot(angles, actual_avg, 'o-', linewidth=2, label='Actual Average', color='blue')
ax5.fill(angles, actual_avg, alpha=0.25, color='blue')

# Plot target scores
target_avg = target_means + [target_means[0]]  # Complete the circle
ax5.plot(angles, target_avg, 'o-', linewidth=2, label='Target Average', color='red')

ax5.set_xticks(angles[:-1])
ax5.set_xticklabels([t.capitalize() for t in traits])
ax5.set_ylim(0, 5)
ax5.set_title('Personality Profile Comparison', pad=20)
ax5.legend(loc='upper right', bbox_to_anchor=(1.3, 1.0))

# 6. Model Performance by Trait
ax6 = plt.subplot(3, 3, 6)
mae_by_trait = []
for target_col, actual_col in zip(target_cols, actual_cols):
    target_numeric = df[target_col].map({'high': 5, 'low': 1})
    mae = np.mean(np.abs(target_numeric - df[actual_col]))
    mae_by_trait.append(mae)

bars = ax6.bar(traits, mae_by_trait, color='lightgreen', alpha=0.8)
ax6.set_title('Mean Absolute Error by Trait')
ax6.set_ylabel('MAE')
ax6.set_xticklabels([t.capitalize() for t in traits], rotation=45)

# Add value labels on bars
for bar, mae in zip(bars, mae_by_trait):
    height = bar.get_height()
    ax6.text(bar.get_x() + bar.get_width()/2., height + 0.01,
             f'{mae:.2f}', ha='center', va='bottom')

# 7. Scatter Plot: Target vs Actual for each trait
ax7 = plt.subplot(3, 3, 7)
colors = ['red', 'blue', 'green', 'orange', 'purple']
for i, (target_col, actual_col, trait, color) in enumerate(zip(target_cols, actual_cols, traits, colors)):
    target_numeric = df[target_col].map({'high': 5, 'low': 1})
    ax7.scatter(target_numeric, df[actual_col], alpha=0.6, label=trait.capitalize(), color=color)

# Add perfect prediction line
ax7.plot([1, 5], [1, 5], 'k--', alpha=0.5, label='Perfect Prediction')
ax7.set_xlabel('Target Score')
ax7.set_ylabel('Actual Score')
ax7.set_title('Target vs Actual Scores')
ax7.legend()
ax7.grid(True, alpha=0.3)

# 8. Personality Combinations Analysis
ax8 = plt.subplot(3, 3, 8)
# Create a summary of personality combinations
personality_summary = df['personality_name'].value_counts().head(10)
bars = ax8.bar(range(len(personality_summary)), personality_summary.values, 
               color='lightblue', alpha=0.8)
ax8.set_title('Top 10 Personality Combinations')
ax8.set_ylabel('Count')
ax8.set_xticks(range(len(personality_summary)))
ax8.set_xticklabels([name.replace('_', '\n') for name in personality_summary.index], 
                    rotation=45, ha='right', fontsize=8)

# 9. Overall Model Performance Summary
ax9 = plt.subplot(3, 3, 9)
ax9.axis('off')

# Calculate overall statistics
overall_mae = np.mean(mae_by_trait)
overall_correlation = np.mean([np.corrcoef(df[target_col].map({'high': 5, 'low': 1}), df[actual_col])[0,1] 
                              for target_col, actual_col in zip(target_cols, actual_cols)])

summary_text = f"""
Model Performance Summary:
• Overall MAE: {overall_mae:.3f}
• Overall Correlation: {overall_correlation:.3f}
• Total Samples: {len(df)}
• Model Used: {df['model'].iloc[0]}

Best Predicted Trait: {traits[np.argmin(mae_by_trait)].capitalize()}
Worst Predicted Trait: {traits[np.argmax(mae_by_trait)].capitalize()}
"""

ax9.text(0.1, 0.5, summary_text, transform=ax9.transAxes, fontsize=12,
         verticalalignment='center', bbox=dict(boxstyle="round,pad=0.3", 
         facecolor="lightgray", alpha=0.8))

plt.tight_layout()
plt.savefig('../data/figures/personality_analysis_visualizations.png', dpi=300, bbox_inches='tight')
plt.show()

# Additional detailed analysis
print("\n=== DETAILED ANALYSIS ===")
print(f"Dataset shape: {df.shape}")
print(f"Model used: {df['model'].unique()[0]}")
print(f"Number of unique personality combinations: {df['personality_name'].nunique()}")

print("\n=== TRAIT-BY-TRAIT ANALYSIS ===")
for target_col, actual_col, trait in zip(target_cols, actual_cols, traits):
    target_numeric = df[target_col].map({'high': 5, 'low': 1})
    mae = np.mean(np.abs(target_numeric - df[actual_col]))
    correlation = np.corrcoef(target_numeric, df[actual_col])[0,1]
    print(f"{trait.capitalize()}:")
    print(f"  MAE: {mae:.3f}")
    print(f"  Correlation: {correlation:.3f}")
    print(f"  Target mean: {target_numeric.mean():.3f}")
    print(f"  Actual mean: {df[actual_col].mean():.3f}")
    print()
