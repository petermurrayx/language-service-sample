# Translation Service

Public-safe Flask service that exposes text translation and TTS passthrough endpoints behind a simple HTML client.

Included:
- Flask app and test client
- Docker, Nginx, and Supervisor config
- `.env.example` with placeholder provider settings

Quick start:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Notes:
- provider credentials are resolved from environment variables or mounted secret files only
