# AGENTS.md

Two kinds of reader:

1. **An AI agent that wants to USE WhatsApp, Telegram, Gmail or Google Drive**: read [docs/AGENT_GUIDE.md](docs/AGENT_GUIDE.md). That is all you need.
2. **An AI agent that will CHANGE this code**: read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), keep the JSON output contract,
   add tests, then run the gate: `python scripts/gate.py` (with the project's venv). Test sends go to `me` only.
