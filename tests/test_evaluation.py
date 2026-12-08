
from scoring.evaluation import evaluate_predictions

# Simulate predictions from a Watcher Agent
predictions = [
    "blk_-3544583377289625738",  # Actual anomaly
    "blk_-1608999687919862906",  # Actual normal
    "blk_7503483334202473044"    # Actual normal
]

# Evaluate the simulated predictions
results = evaluate_predictions(predictions)

print("--- Evaluation Results ---")

for key, value in results.items():

    if isinstance(value, float):
        print(f"{key}: {value:.4f}")
    else:
        print(f"{key}: {value}")
