#!/bin/bash

echo "=========================================="
echo "BINANCE PUMP SCANNER - SETUP"
echo "=========================================="
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version

if [ $? -ne 0 ]; then
    echo "❌ Python 3 not found. Please install Python 3.8 or higher"
    exit 1
fi

echo "✅ Python 3 found"
echo ""

# Install dependencies
echo "Installing dependencies..."
pip3 install -r requirements.txt

if [ $? -ne 0 ]; then
    echo "❌ Failed to install dependencies"
    exit 1
fi

echo "✅ Dependencies installed"
echo ""

# Check if config exists
if [ ! -f "config.json" ]; then
    echo "⚠️  config.json not found"
    echo "   Please edit config.json with your Telegram credentials"
    echo ""
    echo "   Required:"
    echo "   - telegram_token: Get from @BotFather"
    echo "   - telegram_chat_id: Get from @userinfobot"
    echo ""
else
    echo "✅ config.json found"
    
    # Check if config has placeholder values
    if grep -q "YOUR_TELEGRAM_BOT_TOKEN_HERE" config.json; then
        echo "⚠️  Please update config.json with your actual Telegram credentials"
    else
        echo "✅ Config appears to be filled out"
    fi
fi

echo ""
echo "=========================================="
echo "SETUP COMPLETE"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Edit config.json with your Telegram credentials"
echo "2. Test with: python3 test_scanner.py"
echo "3. Run bot: python3 binance_pump_scanner_bot.py"
echo ""
echo "For backtesting:"
echo "  python3 backtest_engine.py --symbol SOLUSDT --days 30"
echo ""
