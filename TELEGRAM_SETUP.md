# 📱 TELEGRAM BOT SETUP GUIDE

## Step 1: Create Your Telegram Bot

1. **Open Telegram** on your phone or computer

2. **Search for BotFather**
   - In the search bar, type: `@BotFather`
   - Click on the verified BotFather (has a blue checkmark)

3. **Start a conversation**
   - Click "START" or send `/start`

4. **Create a new bot**
   - Send the command: `/newbot`
   - BotFather will ask for a name for your bot
   
5. **Choose a name**
   - Enter any name you like (e.g., "My Pump Scanner")
   - Press Enter

6. **Choose a username**
   - Enter a username ending in 'bot' (e.g., "my_pump_scanner_bot")
   - This must be unique across all Telegram
   - Press Enter

7. **Get your token**
   - BotFather will send you a message with your bot token
   - It looks like: `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`
   - **IMPORTANT**: Keep this token secret! Don't share it with anyone
   - Copy this token - you'll need it for config.json

## Step 2: Get Your Chat ID

Method 1 (Using Bot):

1. **Search for userinfobot**
   - In Telegram search: `@userinfobot`

2. **Start the bot**
   - Click "START" or send `/start`

3. **Get your ID**
   - The bot will send you a message with your user ID
   - It's a number like: `123456789`
   - Copy this number - you'll need it for config.json

Method 2 (Using Your Bot):

1. **Find your bot**
   - Search for the bot you just created
   - Use the username you chose (e.g., @my_pump_scanner_bot)

2. **Start your bot**
   - Click "START" or send `/start`
   - Send any message to your bot

3. **Get updates**
   - Open this URL in your browser (replace YOUR_BOT_TOKEN):
   ```
   https://api.telegram.org/botYOUR_BOT_TOKEN/getUpdates
   ```
   
4. **Find your chat ID**
   - Look for `"chat":{"id":123456789`
   - The number after `"id":` is your chat_id

## Step 3: Update config.json

Open `config.json` and update these fields:

```json
{
  "telegram_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
  "telegram_chat_id": "123456789",
  ...
}
```

Replace:
- `123456789:ABCdefGHIjklMNOpqrsTUVwxyz` with YOUR bot token
- `123456789` with YOUR chat ID

## Step 4: Test Your Bot

Run the test:
```bash
python3 test_telegram.py
```

You should receive a test message in Telegram!

## Troubleshooting

### "Unauthorized" error
- ❌ Wrong bot token
- ✅ Double-check you copied the entire token from BotFather

### "Bad Request: chat not found"
- ❌ Wrong chat ID or bot hasn't been started
- ✅ Make sure you've sent `/start` to your bot first
- ✅ Try Method 2 above to get your chat ID

### No messages received
- ❌ Bot might be blocked
- ✅ Check if you have any bots blocked in Telegram settings
- ✅ Delete and recreate the bot if needed

### "Forbidden: bot was blocked by the user"
- ❌ You blocked the bot
- ✅ Go to bot, click on its name, click "Restart"

## Security Tips

🔒 **Keep your token safe!**
- Don't share it in public forums
- Don't commit it to public GitHub repos
- If exposed, use `/revoke` with BotFather to get a new token

🔒 **Chat ID privacy**
- Your chat ID is less sensitive than token
- But still don't share it publicly

## Example Working Config

```json
{
  "telegram_token": "5234567890:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw",
  "telegram_chat_id": "987654321",
  "top_coins_count": 50,
  "scan_interval_seconds": 300,
  "timeframes": ["15m", "1h", "4h"]
}
```

## Testing Connection

Quick test in Python:

```python
import asyncio
import aiohttp

async def test():
    token = "YOUR_TOKEN_HERE"
    chat_id = "YOUR_CHAT_ID_HERE"
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': 'Test message from pump scanner! 🚀'
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as response:
            print(await response.json())

asyncio.run(test())
```

If this prints `{'ok': True, ...}` - you're all set! 🎉

## Next Steps

Once configured:
1. ✅ Run `python3 test_scanner.py` to test without alerts
2. ✅ Run `python3 binance_pump_scanner_bot.py` to start scanning
3. ✅ Wait for pump alerts in your Telegram! 🚀
