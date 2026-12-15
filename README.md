# Backlore bot

Automatic English Shorts about the strange backstories of famous places (UK, USA, Europe) and inventions (AI/tech history).

Flow (every step waits for an OK on Telegram):
1. Bot sends 3 topic ideas → you pick one.
2. Gemini (free, Google-search grounded) writes the script with sources → you approve or reply with changes.
3. Kokoro voice (free, offline) + Cloudflare FLUX pictures (free daily quota) + `bot/compose.py` video → preview on Telegram.
4. You tap **Post** → YouTube, Facebook Reels and Instagram Reels at the best time for US/UK viewers.

Secrets: `GEMINI_API_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `TG_BOT_TOKEN`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`,
`YT_REFRESH_TOKEN`, `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `IG_USER_ID`. Then send `/start` to the Telegram bot.
Settings: `config.json`. Topic pool: `topics.json`. Progress: `state/`.
