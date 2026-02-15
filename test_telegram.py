"""
TEST TELEGRAM CONNECTION
Quick test to verify your Telegram bot is working
"""

import asyncio
import aiohttp
import json


async def test_telegram():
    """Test Telegram bot configuration"""
    
    print("="*60)
    print("TESTING TELEGRAM CONNECTION")
    print("="*60)
    print()
    
    # Load config
    try:
        with open('config.json', 'r') as f:
            config = json.load(f)
    except FileNotFoundError:
        print("❌ config.json not found!")
        print("   Please create config.json first")
        return
    
    token = config.get('telegram_token')
    chat_id = config.get('telegram_chat_id')
    
    # Validate
    if not token or token == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        print("❌ telegram_token not configured!")
        print("   Please update config.json with your bot token")
        return
    
    if not chat_id or chat_id == "YOUR_TELEGRAM_CHAT_ID_HERE":
        print("❌ telegram_chat_id not configured!")
        print("   Please update config.json with your chat ID")
        return
    
    print(f"Bot Token: {token[:10]}...{token[-5:]}")
    print(f"Chat ID: {chat_id}")
    print()
    
    # Test connection
    print("Sending test message...")
    
    async with aiohttp.ClientSession() as session:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        
        payload = {
            'chat_id': chat_id,
            'text': (
                "✅ <b>Test Message</b>\n\n"
                "Your Telegram bot is working correctly!\n\n"
                "The Binance Pump Scanner is ready to send alerts.\n\n"
                "🚀 Happy trading!"
            ),
            'parse_mode': 'HTML'
        }
        
        try:
            async with session.post(url, json=payload) as response:
                result = await response.json()
                
                if result.get('ok'):
                    print("✅ SUCCESS! Check your Telegram for the test message")
                    print()
                    print("Your bot is configured correctly!")
                    print()
                    print("Next steps:")
                    print("  1. Run: python3 test_scanner.py")
                    print("  2. Run: python3 binance_pump_scanner_bot.py")
                else:
                    print(f"❌ ERROR: {result.get('description', 'Unknown error')}")
                    print()
                    print("Common issues:")
                    print("  - Wrong bot token")
                    print("  - Wrong chat ID")
                    print("  - Haven't started bot with /start command")
                    
        except Exception as e:
            print(f"❌ CONNECTION ERROR: {e}")
            print()
            print("Check your internet connection")
    
    print()
    print("="*60)


if __name__ == "__main__":
    asyncio.run(test_telegram())
