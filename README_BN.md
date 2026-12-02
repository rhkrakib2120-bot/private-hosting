# RAKIB AI ENTERPRISE - Railway Standalone

## Upload correctly
Upload the files in this ZIP directly to the ROOT of the GitHub repository.
After upload, the GitHub repository first page must show:
- main.py
- requirements.txt
- railway.toml
- .env.example
- README_BN.md

This standalone version keeps Store and AI functions inside main.py. It does NOT import `bot.storage` or `bot.ai`, so the previous `ModuleNotFoundError: No module named 'bot'` is removed.

## Railway
- Start Command: `python main.py`
- Variables:
  - BOT_TOKEN = BotFather token
  - OPENROUTER_API_KEY = OpenRouter key
  - OPENROUTER_MODEL = openai/gpt-4o-mini
  - ADMIN_IDS = numeric Telegram user ID
  - DATABASE_PATH = /data/bot.sqlite3 (only if Railway Volume is mounted at /data)
  - otherwise DATABASE_PATH = data/bot.sqlite3

Do not upload real secrets to GitHub. Set them only in Railway Variables.
Run one active polling instance for a given bot token.
