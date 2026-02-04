import yaml
import pandas as pd
import sys

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_decision_matrix():
    config = load_config()
    file_path = config['evaluation']['output_file']
    criteria = config['decision_criteria']

    print("\n📊 ANALYZING RESULTS FOR GO/NO-GO DECISION...")
    
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print("❌ Error: Evaluation report not found. Run evaluation first.")
        sys.exit(1)

    if df.empty:
        print("❌ Error: Dataset is empty.")
        sys.exit(1)

    # 1. Calculate Statistics
    avg_score = df['score'].mean()
    threshold = criteria['individual_pass_threshold']
    
    # Count how many rows passed the individual threshold
    pass_count = df[df['score'] >= threshold].shape[0]
    total_count = df.shape[0]
    pass_rate = (pass_count / total_count) * 100

    # 2. Print Summary
    print("-" * 40)
    print(f"Total Queries:      {total_count}")
    print(f"Average Score:      {avg_score:.2f} / 5.0")
    print(f"Pass Rate:          {pass_rate:.2f}% (Queries >= {threshold})")
    print("-" * 40)
    print(f"TARGETS -> Avg: >={criteria['required_average_score']} | Rate: >={criteria['required_pass_rate_percent']}%")
    print("-" * 40)

    # 3. Decision Logic
    is_avg_ok = avg_score >= criteria['required_average_score']
    is_rate_ok = pass_rate >= criteria['required_pass_rate_percent']

    if is_avg_ok and is_rate_ok:
        print("\n✅ DECISION: GO (Deployment Approved)")
        sys.exit(0) # Success exit code
    else:
        print("\n⛔ DECISION: NO-GO (Thresholds not met)")
        print("   Action: Improve dataset or agent configuration.")
        sys.exit(1) # Failure exit code

if __name__ == "__main__":
    run_decision_matrix()