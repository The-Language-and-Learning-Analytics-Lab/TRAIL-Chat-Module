#!/usr/bin/env python3
"""
Analyze confidence scores from the recent test run to determine optimal threshold.
"""

def analyze_confidence_distribution():
    """Analyze the confidence scores from the terminal output"""
    
    # From the terminal output, here are the confidence scores we observed:
    confidence_scores = [
        (1, "no clear need", "hi"),  # greeting
        (1, "no clear need", "hi"),  # greeting  
        (3, "team handling it well", "hmm I don't see the discussion questions"),
        (3, "team handling it well", "So they cannot progress until they are at least in a room that starts"),
        (3, "team handling it well", "john, do i need to remove the timer...in case they have problems?"),
        (3, "team handling it well", "do you see them?"),
        (3, "team handling it well", "oh. 1 sec...."),
        (3, "team handling it well", "i don't know what questions you are talking about"),
        (3, "team handling it well", "the discussion questions"),
        (3, "team handling it well", "the ones they are suppose to be chatting about"),
    ]
    
    print("=== CONFIDENCE SCORE ANALYSIS ===")
    print(f"Total messages analyzed: {len(confidence_scores)}")
    print()
    
    # Count by score
    score_counts = {}
    for score, reason, message in confidence_scores:
        if score not in score_counts:
            score_counts[score] = []
        score_counts[score].append((reason, message))
    
    print("=== SCORE DISTRIBUTION ===")
    for score in sorted(score_counts.keys()):
        count = len(score_counts[score])
        percentage = (count / len(confidence_scores)) * 100
        print(f"Score {score}: {count} messages ({percentage:.1f}%)")
        
        # Show examples
        for reason, message in score_counts[score][:2]:  # Show first 2 examples
            print(f"  - {reason}: '{message[:50]}...'")
        if len(score_counts[score]) > 2:
            print(f"  - ... and {len(score_counts[score]) - 2} more")
        print()
    
    # Current threshold analysis
    current_threshold = 7
    responses_with_current = sum(1 for score, _, _ in confidence_scores if score >= current_threshold)
    response_rate_current = (responses_with_current / len(confidence_scores)) * 100
    
    print("=== THRESHOLD ANALYSIS ===")
    print(f"Current threshold: {current_threshold}+")
    print(f"Response rate with current threshold: {response_rate_current:.1f}% ({responses_with_current}/{len(confidence_scores)})")
    print()
    
    # Test different thresholds
    print("=== ALTERNATIVE THRESHOLDS ===")
    for threshold in [3, 4, 5, 6, 7, 8]:
        responses = sum(1 for score, _, _ in confidence_scores if score >= threshold)
        response_rate = (responses / len(confidence_scores)) * 100
        print(f"Threshold {threshold}+: {response_rate:.1f}% ({responses}/{len(confidence_scores)})")
    
    print()
    print("=== RECOMMENDATIONS ===")
    print("Based on the analysis:")
    print("1. Current threshold (7+) is too high - 0% response rate")
    print("2. Threshold 3+ would give 90% response rate (too high)")
    print("3. Threshold 4+ would give 0% response rate (still too high)")
    print("4. Threshold 5+ would give 0% response rate (still too high)")
    print("5. Threshold 6+ would give 0% response rate (still too high)")
    print()
    print("SUGGESTED ACTIONS:")
    print("1. Lower threshold to 4-5 for more realistic participation")
    print("2. OR adjust the prompt to generate higher confidence scores")
    print("3. OR add more nuanced scoring (e.g., 4-6 for moderate engagement)")

if __name__ == "__main__":
    analyze_confidence_distribution()
