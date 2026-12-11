from pathlib import Path
import joblib
import pandas as pd

model = joblib.load(Path(__file__).with_name("model.joblib"))

def predict_hours(task_type, estimate, days_left):
    X = pd.DataFrame([{
        "task_type": task_type,
        "estimate": estimate,
        "days_left": days_left,
    }])
    return round(float(model.predict(X)[0]), 1)