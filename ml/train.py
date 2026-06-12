"""
Train the XGBoost fraud classifier and save the model.

Run: python -m ml.train   (from atlas/ root)

Output: ml/models/xgb_triage_v1.json
"""
import os
import json

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.metrics import (
    classification_report,
    roc_auc_score,
    average_precision_score,
)

from ml.data.generate import generate_dataset
from ml.features import FEATURE_NAMES

MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "xgb_triage_v1.json")
META_PATH = os.path.join(os.path.dirname(__file__), "models", "xgb_triage_v1_meta.json")


def train():
    print("=== Generating synthetic training data ===")
    df = generate_dataset()
    print(f"Dataset: {len(df):,} rows  |  fraud rate: {df['label'].mean()*100:.1f}%\n")

    X = df[FEATURE_NAMES].values.astype(np.float32)
    y = df["label"].values.astype(np.int32)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    scale_pos_weight = (y_train == 0).sum() / (y_train == 1).sum()

    model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        eval_metric="aucpr",
        random_state=42,
        n_jobs=-1,
    )

    print("=== Training ===")
    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        verbose=False,
    )

    print("=== Evaluation ===")
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]

    roc = roc_auc_score(y_test, y_prob)
    pr = average_precision_score(y_test, y_prob)
    print(f"ROC-AUC : {roc:.4f}")
    print(f"PR-AUC  : {pr:.4f}")
    print()
    print(classification_report(y_test, y_pred, target_names=["legit", "fraud"]))

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(model, X, y, cv=cv, scoring="roc_auc", n_jobs=-1)
    print(f"5-fold CV ROC-AUC: {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")

    print(f"\n=== Saving model → {MODEL_PATH} ===")
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    model.save_model(MODEL_PATH)

    meta = {
        "model_version": "xgb-v1",
        "features": FEATURE_NAMES,
        "roc_auc": round(roc, 4),
        "pr_auc": round(pr, 4),
        "cv_roc_auc_mean": round(float(cv_scores.mean()), 4),
        "cv_roc_auc_std": round(float(cv_scores.std()), 4),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "fraud_rate": round(float(y.mean()), 4),
    }
    with open(META_PATH, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"Metadata → {META_PATH}")
    print("Done.")


if __name__ == "__main__":
    train()
