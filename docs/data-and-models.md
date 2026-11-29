# Dataset and ML reproducibility
## SMS baseline
The UCI SMS Spam Collection is a historical spam/ham corpus, not a verified fraud corpus. Review its source terms and privacy considerations before use. No real dataset has been downloaded in this development session.
Source: https://archive.ics.uci.edu/dataset/228/sms+spam+collection
Download the ZIP from the source and extract the tab-separated SMSSpamCollection file. Keep it outside Git.
From the repository root:
```sh
python3 ai-services/train_sms.py /path/to/SMSSpamCollection --output models/sms.json
docker compose up --build -d
```
The command writes JSON model weights and a metrics report next to the model, both excluded from version control. The inference service loads the local artifact on demand. Restart inference when replacing weights. Without the artifact, SMS requests return 503 instead of a fabricated score.
The trainer removes normalized exact duplicates and conflicting labels, uses a reproducible stratified holdout, and records input SHA-256, class metrics and abstention coverage. Near-duplicate, campaign and chronological split evaluation remain required before real-world deployment. The model score is not a calibrated fraud probability. Tests use small fixtures only to verify algorithm behavior.
## Next datasets
URL: PhiUSIIL, use only features available at inference and guard against leakage.
Job postings: EMSCAD, separate company and duplicate descriptions across splits.
Email: licensed corpora with privacy controls.
Audio/video: research datasets with usage restrictions; review licensing and compute requirements.
No paid API or external scan is required for the initial local detector.

## Phase 8 pipeline
See [Phase 8](phase-8.md). The earlier raw SMS trainer is a historical baseline; Phase 9 must consume prepared, checksum-verified real splits and apply matching feature transformations at inference. Do not train on fixture outputs or mix test data into training.

## Phase 9 training
Use [Phase 9 guide](phase-9.md). The new trainer consumes only the catalogued nonfixture Phase 8 artifacts; existing raw SMS baseline remains compatibility-only. The inference service uses shared preprocessing and portable JSON artifacts. Model scores are not calibrated fraud probabilities.
