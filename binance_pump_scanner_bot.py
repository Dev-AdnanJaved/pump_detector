"""
BINANCE FUTURES PUMP SCANNER BOT
Real-time detection of pump patterns with Telegram alerts

Features:
- Scans top volume coins on Binance Futures
- Multi-timeframe analysis (15m, 1h, 4h)
- Real-time volume spike detection
- EMA alignment monitoring
- Telegram alerts with detailed analysis
- Configurable via config.json
"""

import asyncio
import aiohttp
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from collections import defaultdict
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('pump_scanner.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class BinanceFuturesAPI:
    """Handle Binance Futures API requests"""
    
    BASE_URL = "https://fapi.binance.com"
    
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session
    
    async def get_top_volume_symbols(self, limit: int = 50) -> List[str]:
        """Get top volume trading pairs"""
        try:
            url = f"{self.BASE_URL}/fapi/v1/ticker/24hr"
            async with self.session.get(url) as response:
                data = await response.json()
                
            # Filter USDT pairs only and sort by volume
            usdt_pairs = [
                item for item in data 
                if item['symbol'].endswith('USDT') and 
                float(item['quoteVolume']) > 10000000  # Min $10M volume
            ]
            
            # Sort by quote volume (USD volume)
            sorted_pairs = sorted(
                usdt_pairs, 
                key=lambda x: float(x['quoteVolume']), 
                reverse=True
            )
            
            symbols = [item['symbol'] for item in sorted_pairs[:limit]]
            logger.info(f"Found {len(symbols)} top volume symbols")
            return symbols
            
        except Exception as e:
            logger.error(f"Error fetching symbols: {e}")
            return []
    
    async def get_klines(
        self, 
        symbol: str, 
        interval: str, 
        limit: int = 500
    ) -> Optional[pd.DataFrame]:
        """Fetch OHLCV data for a symbol"""
        try:
            url = f"{self.BASE_URL}/fapi/v1/klines"
            params = {
                'symbol': symbol,
                'interval': interval,
                'limit': limit
            }
            
            async with self.session.get(url, params=params) as response:
                data = await response.json()
            
            if not data or isinstance(data, dict):
                return None
            
            df = pd.DataFrame(data, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base',
                'taker_buy_quote', 'ignore'
            ])
            
            # Convert to numeric
            for col in ['open', 'high', 'low', 'close', 'volume', 'quote_volume']:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching klines for {symbol}: {e}")
            return None


class TechnicalAnalyzer:
    """Calculate technical indicators"""
    
    @staticmethod
    def calculate_ema(data: pd.Series, period: int) -> pd.Series:
        """Calculate EMA"""
        return data.ewm(span=period, adjust=False).mean()
    
    @staticmethod
    def calculate_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    @staticmethod
    def analyze_timeframe(df: pd.DataFrame) -> Dict:
        """Analyze single timeframe data"""
        if df is None or len(df) < 200:
            return {'error': 'Insufficient data'}
        
        # Calculate indicators
        df = df.copy()
        df['ema_9'] = TechnicalAnalyzer.calculate_ema(df['close'], 9)
        df['ema_21'] = TechnicalAnalyzer.calculate_ema(df['close'], 21)
        df['ema_50'] = TechnicalAnalyzer.calculate_ema(df['close'], 50)
        df['ema_200'] = TechnicalAnalyzer.calculate_ema(df['close'], 200)
        
        df['vol_ma_20'] = df['volume'].rolling(20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_ma_20']
        df['rsi'] = TechnicalAnalyzer.calculate_rsi(df['close'], 14)
        
        # Get latest data
        latest = df.iloc[-1]
        recent_10 = df.tail(10)
        recent_20 = df.tail(20)
        
        # Calculate metrics
        avg_vol_ratio = recent_10['vol_ratio'].mean()
        max_vol_spike = recent_10['vol_ratio'].max()
        vol_trend = recent_20['volume'].pct_change().mean() * 100
        
        price_above_ema9_pct = ((latest['close'] / latest['ema_9']) - 1) * 100
        price_above_ema21_pct = ((latest['close'] / latest['ema_21']) - 1) * 100
        
        # Check conditions
        ema_aligned = (
            latest['ema_9'] > latest['ema_21'] > latest['ema_50']
        )
        
        # Calculate score
        score = 0
        
        # Tier 1 (30 points)
        if ema_aligned:
            score += 10
        if price_above_ema9_pct > 3:
            score += 10
        if avg_vol_ratio > 1.2:
            score += 10
        
        # Tier 2 (30 points)
        if latest['rsi'] > 65:
            score += 8
        if vol_trend > 30:
            score += 8
        if avg_vol_ratio > 1.5:
            score += 7
        if max_vol_spike > 3:
            score += 7
        
        # Tier 3 (40 points)
        if latest['rsi'] > 80:
            score += 15
        if max_vol_spike > 5:
            score += 15
        if price_above_ema9_pct > 10:
            score += 10
        
        return {
            'score': score,
            'price': float(latest['close']),
            'ema_aligned': ema_aligned,
            'price_above_ema9_pct': float(price_above_ema9_pct),
            'price_above_ema21_pct': float(price_above_ema21_pct),
            'avg_vol_ratio': float(avg_vol_ratio),
            'max_vol_spike': float(max_vol_spike),
            'vol_trend_pct': float(vol_trend),
            'rsi': float(latest['rsi']),
            'ema_9': float(latest['ema_9']),
            'ema_21': float(latest['ema_21']),
            'ema_50': float(latest['ema_50']),
            'volume_24h': float(recent_20['volume'].sum()),
        }


class TelegramBot:
    """Handle Telegram notifications"""
    
    def __init__(self, token: str, chat_id: str, session: aiohttp.ClientSession):
        self.token = token
        self.chat_id = chat_id
        self.session = session
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.last_alert_time = defaultdict(lambda: 0)
        self.alert_cooldown = 3600  # 1 hour cooldown per symbol
    
    async def send_message(self, text: str, parse_mode: str = "HTML"):
        """Send message to Telegram"""
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                'chat_id': self.chat_id,
                'text': text,
                'parse_mode': parse_mode,
                'disable_web_page_preview': True
            }
            
            async with self.session.post(url, json=payload) as response:
                if response.status != 200:
                    logger.error(f"Telegram error: {await response.text()}")
                    return False
                return True
                
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}")
            return False
    
    def can_send_alert(self, symbol: str) -> bool:
        """Check if we can send alert (cooldown check)"""
        current_time = time.time()
        if current_time - self.last_alert_time[symbol] < self.alert_cooldown:
            return False
        return True
    
    def mark_alert_sent(self, symbol: str):
        """Mark alert as sent"""
        self.last_alert_time[symbol] = time.time()
    
    def format_pump_alert(
        self, 
        symbol: str, 
        analysis: Dict, 
        confidence: str
    ) -> str:
        """Format pump detection alert"""
        
        emoji_map = {
            'HIGH': '🚀',
            'MEDIUM': '⚠️',
            'LOW': '📊'
        }
        
        emoji = emoji_map.get(confidence, '📊')
        
        message = f"""
{emoji} <b>PUMP SIGNAL DETECTED</b> {emoji}

<b>Symbol:</b> {symbol}
<b>Confidence:</b> {confidence}
<b>Score:</b> {analysis['score']}/100

<b>📊 KEY METRICS:</b>
• Price: ${analysis['price']:.8f}
• Price vs EMA9: {analysis['price_above_ema9_pct']:+.2f}%
• Price vs EMA21: {analysis['price_above_ema21_pct']:+.2f}%
• EMA Aligned: {'✅' if analysis['ema_aligned'] else '❌'}

<b>📈 VOLUME:</b>
• Avg Ratio: {analysis['avg_vol_ratio']:.2f}x
• Max Spike: {analysis['max_vol_spike']:.2f}x
• Trend: {analysis['vol_trend_pct']:+.1f}%

<b>📉 MOMENTUM:</b>
• RSI: {analysis['rsi']:.1f}

<b>🎯 TRADING LEVELS:</b>
• Entry: ${analysis['price']:.8f}
• Stop Loss: ${analysis['ema_9'] * 0.95:.8f} (5% below EMA9)
• Target 1: ${analysis['price'] * 1.30:.8f} (+30%)
• Target 2: ${analysis['price'] * 1.60:.8f} (+60%)
• Target 3: ${analysis['price'] * 2.00:.8f} (+100%)

<b>⏰ Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

<i>Check Binance Futures for entry</i>
"""
        return message


class PumpScanner:
    """Main scanner orchestrator"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.session = None
        self.binance = None
        self.telegram = None
        self.analyzer = TechnicalAnalyzer()
        self.running = False
        
        # Stats
        self.scan_count = 0
        self.alerts_sent = 0
        self.start_time = time.time()
    
    async def initialize(self):
        """Initialize connections"""
        self.session = aiohttp.ClientSession()
        self.binance = BinanceFuturesAPI(self.session)
        self.telegram = TelegramBot(
            self.config['telegram_token'],
            self.config['telegram_chat_id'],
            self.session
        )
        
        # Send startup message
        await self.telegram.send_message(
            "✅ <b>Pump Scanner Started</b>\n\n"
            f"Monitoring top {self.config['top_coins_count']} coins\n"
            f"Scan interval: {self.config['scan_interval_seconds']}s\n"
            f"Timeframes: {', '.join(self.config['timeframes'])}"
        )
        logger.info("Scanner initialized")
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.session:
            await self.session.close()
        logger.info("Scanner cleaned up")
    
    async def scan_symbol(self, symbol: str) -> Optional[Dict]:
        """Scan a single symbol across timeframes"""
        try:
            analyses = {}
            
            for timeframe in self.config['timeframes']:
                df = await self.binance.get_klines(symbol, timeframe, 500)
                if df is not None:
                    analysis = self.analyzer.analyze_timeframe(df)
                    if 'error' not in analysis:
                        analyses[timeframe] = analysis
            
            if not analyses:
                return None
            
            # Use 1h as primary, fallback to 4h
            if '1h' in analyses:
                primary = analyses['1h']
                primary_tf = '1h'
            elif '4h' in analyses:
                primary = analyses['4h']
                primary_tf = '4h'
            else:
                return None
            
            # Calculate overall metrics
            total_score = sum(a['score'] for a in analyses.values())
            avg_score = total_score / len(analyses)
            aligned_count = sum(1 for a in analyses.values() if a['ema_aligned'])
            
            # Determine signal strength
            tier1_met = (
                primary['ema_aligned'] and
                primary['price_above_ema9_pct'] > 3 and
                primary['avg_vol_ratio'] > 1.2
            )
            
            if tier1_met and primary['score'] >= 60 and aligned_count >= 2:
                signal = 'STRONG'
                confidence = 'HIGH'
            elif tier1_met and primary['score'] >= 40:
                signal = 'MODERATE'
                confidence = 'MEDIUM'
            elif primary['score'] >= 30:
                signal = 'WEAK'
                confidence = 'LOW'
            else:
                signal = 'NONE'
                confidence = 'NONE'
            
            return {
                'symbol': symbol,
                'signal': signal,
                'confidence': confidence,
                'primary_tf': primary_tf,
                'primary_analysis': primary,
                'all_analyses': analyses,
                'total_score': total_score,
                'avg_score': avg_score,
                'aligned_count': aligned_count
            }
            
        except Exception as e:
            logger.error(f"Error scanning {symbol}: {e}")
            return None
    
    async def scan_all_symbols(self):
        """Scan all symbols"""
        try:
            # Get top symbols
            symbols = await self.binance.get_top_volume_symbols(
                self.config['top_coins_count']
            )
            
            if not symbols:
                logger.warning("No symbols found")
                return
            
            logger.info(f"Scanning {len(symbols)} symbols...")
            
            # Scan all symbols
            tasks = [self.scan_symbol(symbol) for symbol in symbols]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Filter valid results
            valid_results = [
                r for r in results 
                if r and not isinstance(r, Exception) and r['signal'] != 'NONE'
            ]
            
            # Sort by score
            valid_results.sort(key=lambda x: x['avg_score'], reverse=True)
            
            # Send alerts
            for result in valid_results:
                if result['confidence'] in ['HIGH', 'MEDIUM']:
                    await self.send_alert(result)
            
            self.scan_count += 1
            
            # Log summary
            logger.info(
                f"Scan #{self.scan_count} complete. "
                f"Found {len(valid_results)} signals. "
                f"Alerts sent: {self.alerts_sent}"
            )
            
        except Exception as e:
            logger.error(f"Error in scan_all_symbols: {e}")
    
    async def send_alert(self, result: Dict):
        """Send alert for detected pump"""
        symbol = result['symbol']
        
        # Check cooldown
        if not self.telegram.can_send_alert(symbol):
            logger.info(f"Skipping alert for {symbol} (cooldown)")
            return
        
        # Send alert
        message = self.telegram.format_pump_alert(
            symbol,
            result['primary_analysis'],
            result['confidence']
        )
        
        success = await self.telegram.send_message(message)
        
        if success:
            self.telegram.mark_alert_sent(symbol)
            self.alerts_sent += 1
            logger.info(f"Alert sent for {symbol}")
    
    async def run(self):
        """Main run loop"""
        self.running = True
        
        await self.initialize()
        
        try:
            while self.running:
                await self.scan_all_symbols()
                
                # Wait for next scan
                await asyncio.sleep(self.config['scan_interval_seconds'])
                
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
        except Exception as e:
            logger.error(f"Fatal error in run loop: {e}")
        finally:
            await self.cleanup()
    
    def stop(self):
        """Stop scanner"""
        self.running = False


async def main():
    """Main entry point"""
    
    # Load config
    try:
        with open('config.json', 'r') as f:
            config = json.load(f)
    except FileNotFoundError:
        logger.error("config.json not found!")
        return
    
    # Validate config
    required_fields = [
        'telegram_token', 'telegram_chat_id', 
        'top_coins_count', 'scan_interval_seconds'
    ]
    
    for field in required_fields:
        if field not in config:
            logger.error(f"Missing required config field: {field}")
            return
    
    # Create and run scanner
    scanner = PumpScanner(config)
    
    try:
        await scanner.run()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        scanner.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown complete")
