# Local preview
Clone the private repository using your own authenticated Git client.
Copy .env.example to .env and replace the placeholder with a random local password.
Run docker compose up --build -d, then open http://localhost:8080.
Try TEXT: "Act now and pay an upfront fee using a gift card."
The expected heuristic score is 70. No validated model yet.
Run docker compose logs -f to troubleshoot; docker compose down to stop.
Only loopback is published. Do not tunnel or publicly deploy until authentication, quotas, and privacy controls are complete.
Current frontend is intentionally dependency-free HTML/JS for the first integration slice; React/Next.js remains the planned product UI.
CI includes detector tests, Java build and Compose smoke testing; do not claim pass until run results are observed.

Optional trained SMS classifier: see [data and models](data-and-models.md). SMS returns 503 until a local model is generated. Raw datasets and model artifacts are not committed.
