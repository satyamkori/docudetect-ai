# Probability Calibration, Base Rates, and Uncertainty Communication

Source ID: DOC-CALIB-03

## Why Raw Classifier Outputs Are Not Calibrated Probabilities
Neural networks and boosted trees often output overconfident probabilities (clustering near 0.0 or 1.0). Post-hoc calibration—such as **Platt Scaling (logistic regression)** or **Isotonic Regression** fitted on a held-out calibration split—aligns predicted scores with empirical accuracy (Guo et al., 2017; Platt, 1999).

## Key Evaluation Metrics
- **ROC-AUC**: Measures ranking separation across thresholds, independent of cutoff choice.
- **False Positive Rate (FPR) at Fixed Recall / Threshold**: Critical in document forensics, where falsely flagging human work carries high real-world cost.
- **Brier Score & Expected Calibration Error (ECE)**: Quantify whether a predicted 0.80 actually corresponds to ~80% positive frequency on held-out data.

## Base-Rate Fallacy in Document Screening
Even a detector with 95% sensitivity and a 2% false-positive rate yields many false alarms when true AI prevalence is low (e.g., 5%). Furthermore, **P(AI-written | features)** in a deployment setting depends on the real-world base rate, which differs from a 50/50 balanced benchmark dataset.

## Document-Level Aggregation
A simple arithmetic mean of paragraph scores is **not** a calibrated document-level probability of AI authorship. Instead, analysts should inspect:
- Word-weighted distribution across human-associated, mixed/uncertain, and AI-associated bands.
- Cross-paragraph score standard deviation (elevated variance indicates possible mixed authoring).
- Confidence intervals that expand for short paragraphs or OCR-noisy extractions.
