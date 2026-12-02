# RAKIB AI ENTERPRISE — নিরাপদ Starter Project

## জরুরি নিরাপত্তা
এই কথোপকথনে Bot Token প্রকাশিত হয়েছে। BotFather-এ `/revoke` দিয়ে পুরোনো token বাতিল করে নতুন token তৈরি করুন। পুরোনো token আর ব্যবহার করবেন না। নতুন token কাউকে চ্যাটে পাঠাবেন না।

আগে প্রকাশিত OpenRouter key-গুলিও revoke করে নতুন key তৈরি করুন।

## Railway-তে চালু
1. ZIP extract করে GitHub repository-তে আপলোড করুন।
2. Railway-তে New Project → Deploy from GitHub Repo নির্বাচন করুন।
3. Railway Variables-এ `.env.example`-এর মানগুলো যোগ করুন:
   - `BOT_TOKEN`: BotFather থেকে নতুন token
   - `OPENROUTER_API_KEY`: নতুন OpenRouter key
   - `OPENROUTER_MODEL`: পছন্দের OpenRouter model slug
   - `ADMIN_IDS`: আপনার নিজের Telegram numeric user ID
4. Deploy করুন। Logs-এ `RAKIB AI starting` দেখুন।
5. বটকে Telegram-এ `/start` পাঠান।

## Admin commands
- `/boton` — বট চালু
- `/botoff` — AI reply বন্ধ; কোনো OFF notice পাঠাবে না
- `/online` — ম্যানুয়ালি Rakib presence online
- `/offline` — ম্যানুয়ালি Rakib presence offline
- `/status` — বট ও presence status
- `/stats` — ব্যবহার পরিসংখ্যান
- `/setofflinemsg TEXT` — অফলাইন বার্তা পরিবর্তন
- `/block USER_ID` — user block
- `/unblock USER_ID` — user unblock

## নতুন সুবিধা
- প্রতি ব্যবহারকারীর request cooldown এবং দৈনিক সীমা (Railway Variables থেকে নিয়ন্ত্রণযোগ্য)
- সীমিত কথোপকথন history—আগের প্রশ্নের প্রসঙ্গ ধরে উত্তর
- `/privacy`, `/forgetme`, `/clearhistory` দিয়ে history ও privacy নিয়ন্ত্রণ
- `/stats` দিয়ে admin usage overview
- `/setofflinemsg TEXT` দিয়ে offline notice কাস্টমাইজ
- Admin action audit log, SQLite WAL mode, input length guard, Telegram-এ বড় উত্তর ভাগ করে পাঠানো
- AI provider response validation এবং নিরাপদ error logging

## Group behaviour
গ্রুপে বটকে mention করলে বা বটের মেসেজে reply করলে AI উত্তর দেয়। BotFather privacy mode চালু থাকলে mention/reply আচরণ Telegram-এর privacy settings-এর ওপর নির্ভর করে। গ্রুপে বটকে প্রয়োজনীয় permission দিন।

## গুরুত্বপূর্ণ সীমাবদ্ধতা
- Telegram Bot API ব্যক্তিগত অ্যাকাউন্টের প্রকৃত online/last-seen status পড়তে পারে না। `/online` ও `/offline` হলো ম্যানুয়াল presence।
- এই সংস্করণে promotion manager, browser-based admin dashboard, PostgreSQL, scheduled ads, real-time attack mitigation এবং automated backups এখনো অন্তর্ভুক্ত নয়।
- Railway-র ephemeral filesystem-এ SQLite ডেটা deploy/restart-এ হারাতে পারে। স্থায়ী ডেটার জন্য Railway PostgreSQL যোগ করে database layer migrate করুন, অথবা persistent volume ব্যবহার করুন।
- কোনো সিস্টেম 100% attack-proof নয়। Railway account-এ MFA চালু রাখুন, secrets নিয়মিত rotate করুন এবং usage limits সেট করুন।
- একাধিক Railway replica চালাবেন না: polling bot-এর জন্য একটিমাত্র active instance রাখুন।

## নতুন environment variables
- `USER_COOLDOWN_SECONDS=8` — প্রতি user-এর request-এর ন্যূনতম বিরতি
- `DAILY_USER_LIMIT=100` — দৈনিক request সীমা; `0` দিলে সীমাহীন
- `HISTORY_MESSAGES=10` — AI-তে পাঠানো সাম্প্রতিক user/assistant message সংখ্যা (সর্বোচ্চ 20)
- `MAX_PROMPT_CHARS=4000` — সর্বোচ্চ input দৈর্ঘ্য

History SQLite-এ থাকে এবং পরবর্তী উত্তর তৈরির জন্য OpenRouter-এ পাঠানো হয়। `/privacy` দিয়ে ব্যবহারকারীকে জানানো হয়; `/forgetme` তার history ও usage record মুছে দেয়। Production-এ স্থায়ী PostgreSQL বা Railway Volume ব্যবহার করুন।

## নিরাপত্তা
`.env` বা আসল token GitHub-এ commit করবেন না। Admin ID নিজের numeric Telegram user ID হতে হবে; username নয়।


## Railway deploy checklist (fixed package layout)
1. Upload the CONTENTS of this project folder to the GitHub repository root (so `main.py`, `requirements.txt`, `railway.toml`, and `bot/` are at the root).
2. Confirm `bot/__init__.py`, `bot/storage.py`, and `bot/ai.py` exist.
3. Railway Settings > Build/Deploy: start command is `python main.py`.
4. Railway Variables must include `BOT_TOKEN`, `OPENROUTER_API_KEY`, and your numeric `ADMIN_IDS`.
5. Add a Railway Volume mounted at `/data` for persistent SQLite storage and set `DATABASE_PATH=/data/bot.sqlite3`.
6. Redeploy. The bot uses Telegram long polling; run only one active instance for this bot token.

Do not upload real API keys or bot tokens to GitHub. Set secrets only in Railway Variables.
