# Development scripts
- bash scripts/init-local.sh: initialize .env without overwriting existing credentials.
- python3 scripts/smoke.py: verify local gateway, database and scan API with harmless fixtures.
- python3 scripts/smoke.py --restart: also restart the database/backend and verify durable metadata. This interrupts the local application and adds two harmless scan rows.
No script provisions cloud resources or publishes the app.
