# Phase 9: supervised model training and evaluation
## Scope
SMS: TF-IDF word unigrams/bigrams, Multinomial Naive Bayes (two alpha values), balanced Logistic Regression (two C values), balanced Linear SVM (two C values). URL: 14 inference-available lexical features, standardized balanced Logistic Regression (two C values), Random Forest and Extra Trees (two depth values each). Six candidates per task. Extra Trees is a CPU-friendly tree ensemble alternative; XGBoost not included in this baseline. No external paid APIs, GPU or job/email/media training in this phase.

## Reproducibility and evaluation
Read the existing Phase 8 manifest and three split hashes; require nonfixture catalogued data, exact counts, unique IDs and group-disjoint splits. No refit on test. Fit TF-IDF/scaler and model on train only; select by validation F1, then precision and coverage, fixed rounded score threshold 50. Evaluate only the selected model on test. Record all candidate validation results, test confusion counts, accuracy, precision, recall, F1, ROC-AUC, average precision (PR summary), coverage and abstentions. Positive abstentions count against recall; all abstentions count against accuracy; AUC/AP cover only known examples. SVM sigmoid margin is uncalibrated; no score is a verified probability. The original historical group split is not prospective or near-duplicate/campaign validation. Source distribution differs from production; no guarantee against evolving scams. Model activation is explicit, after reviewing false negatives and limitations, not automatic. No quality claims before actual results.

## Artifacts and inference
Portable JSON TF-IDF weights, linear coefficients or bounded forest trees; no pickle/joblib. Validate predictions against sklearn on validation data, max absolute discrepancy 1e-6. Report includes input/split provenance via manifest hash, training seed, versions, selected settings, artifact SHA-256 and held-out metrics. Versioned run directories stay under ignored models/runs. Model IDs use a 20-hex prefix of the canonical artifact hash; full checksum verified on activation. Explicit activation replaces only the active model file atomically; prior run retained for rollback by reactivation. Restart inference after activation. Model vocabulary may retain sensitive words; keep artifacts local and do not distribute. No user scan data is used for training. Shared features.py used during serving and preparation. URL rule scanning remains unchanged; URL_ML is a separate scan type, missing model returns 503. SMS prioritizes activated model, otherwise uses existing legacy artifact if present or 503. Unknown SMS vocabulary abstains; persisted score null. URL_ML uses separate uncalibrated score kind; V5 expands DB constraints without rewriting history. Explanations identify model family, matched term count (not words), URL lexical signals, and limitations. URL global feature importance and training-feature summary included in report, not causal or local explanations. SMS aggregate length baseline recorded; online drift detection, calibrated scores and automated model registry deferred. Existing request counters remain operational.

## Run on Mac from project root
```bash
git pull --ff-only
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r ml_pipeline/requirements.txt
python -m unittest discover -s ml_pipeline/tests -v
python -m ml_pipeline.train sms
python -m ml_pipeline.train url
```
Use the printed artifact directory for each reviewed report. If multiple prepared versions exist, pass --prepared with the intended directory. Do not select models using test results. To activate, substitute the actual printed directory (do not type placeholders):
```bash
python -m ml_pipeline.activate models/runs/sms/sms-ACTUAL_HASH --reviewed
python -m ml_pipeline.activate models/runs/url/url-ACTUAL_HASH --reviewed
bash scripts/backup-db.sh
docker compose up --build -d --wait --wait-timeout 180
docker compose restart inference
python scripts/phase9-test.py
```
Only run migration after successful backup. Run previous smoke, phase4, phase5, phase6 outage, phase7 scripts and detector tests to verify compatibility. CI tests synthetic in-memory estimators and missing-model behavior, not real-data accuracy. Unit-test fixture models are never saved or activated. Model training is on CPU, two forest workers. Actual resource use and duration vary. No training data or credentials are committed. No public deployment or paid resources.

## Local verification record
Developer terminal and UI screenshots confirm 6 ML tests, real SMS and URL training and activation, four healthy containers, onboarding and Phase 9 integration checks passed twice, including persisted model results. SMS Linear SVM C=0.5 historical test accuracy 99.02%, F1 96.55%, 512 test rows (42 TP, 1 FP, 465 TN, 2 FN, 2 negative abstentions); URL forest historical test accuracy 99.53%, F1 99.23%, 23,874 test rows (7305 TP, 11 FP, 16456 TN, 102 FN). Not prospective validation. Core Phase 9 gate passed. Email testing and public production security pending.
