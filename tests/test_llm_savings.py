
from scoring.evaluation import evaluate_llm_savings

# Simulate the analysis of 100 incidents
total_incidents = 100

# Assume 35 incidents required an LLM call
llm_calls = 35

# Evaluate the effectiveness of shared memory
results = evaluate_llm_savings(
    total_incidents,
    llm_calls
)

print("--- LLM Savings Evaluation ---")

print("Total incidents:", results["total_incidents"])
print("Actual LLM calls:", results["llm_calls"])
print("LLM calls saved:", results["llm_calls_saved"])
print(f"Savings rate: {results['savings_rate']:.2%}")
