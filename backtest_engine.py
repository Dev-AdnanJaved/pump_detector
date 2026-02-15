"""
BACKTESTING ENGINE
Test pump detection strategy on historical data

Usage:
    python3 backtest_engine.py --symbol BTCUSDT --days 30
"""

import asyncio
import aiohttp
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
import argparse
import json

from binance_pump_scanner_bot import BinanceFuturesAPI, TechnicalAnalyzer


class Backtester:
    """Backtest pump detection strategy"""
    
    def __init__(self):
        self.session = None
        self.binance = None
        self.analyzer = TechnicalAnalyzer()
        self.trades = []
    
    async def initialize(self):
        """Setup connections"""
        self.session = aiohttp.ClientSession()
        self.binance = BinanceFuturesAPI(self.session)
    
    async def cleanup(self):
        """Cleanup"""
        if self.session:
            await self.session.close()
    
    async def get_historical_data(
        self, 
        symbol: str, 
        interval: str, 
        days: int
    ) -> pd.DataFrame:
        """Fetch historical data"""
        # Binance limit is 1500 candles per request
        if interval == '15m':
            candles_per_day = 96
        elif interval == '1h':
            candles_per_day = 24
        elif interval == '4h':
            candles_per_day = 6
        else:
            candles_per_day = 1
        
        total_candles = days * candles_per_day
        limit = min(total_candles, 1500)
        
        df = await self.binance.get_klines(symbol, interval, limit)
        return df
    
    def simulate_trade(
        self,
        entry_price: float,
        entry_idx: int,
        df: pd.DataFrame,
        stop_loss_pct: float = 5,
        take_profit_pct: float = 100
    ) -> Dict:
        """Simulate a trade from entry point"""
        
        stop_loss = entry_price * (1 - stop_loss_pct / 100)
        take_profit = entry_price * (1 + take_profit_pct / 100)
        
        # Check subsequent candles
        for i in range(entry_idx + 1, len(df)):
            low = df.iloc[i]['low']
            high = df.iloc[i]['high']
            
            # Check stop loss
            if low <= stop_loss:
                return {
                    'exit_price': stop_loss,
                    'exit_idx': i,
                    'exit_reason': 'STOP_LOSS',
                    'pnl_pct': -stop_loss_pct,
                    'bars_held': i - entry_idx
                }
            
            # Check take profit
            if high >= take_profit:
                return {
                    'exit_price': take_profit,
                    'exit_idx': i,
                    'exit_reason': 'TAKE_PROFIT',
                    'pnl_pct': take_profit_pct,
                    'bars_held': i - entry_idx
                }
        
        # Still holding
        final_price = df.iloc[-1]['close']
        return {
            'exit_price': final_price,
            'exit_idx': len(df) - 1,
            'exit_reason': 'END_OF_DATA',
            'pnl_pct': ((final_price / entry_price) - 1) * 100,
            'bars_held': len(df) - entry_idx
        }
    
    async def backtest_symbol(
        self,
        symbol: str,
        interval: str = '1h',
        days: int = 30,
        min_score: int = 60
    ) -> Dict:
        """Backtest on a single symbol"""
        
        print(f"\n{'='*60}")
        print(f"BACKTESTING {symbol} on {interval} for {days} days")
        print(f"{'='*60}\n")
        
        # Fetch data
        df = await self.get_historical_data(symbol, interval, days)
        
        if df is None or len(df) < 200:
            return {'error': 'Insufficient data'}
        
        # Calculate indicators
        df['ema_9'] = self.analyzer.calculate_ema(df['close'], 9)
        df['ema_21'] = self.analyzer.calculate_ema(df['close'], 21)
        df['ema_50'] = self.analyzer.calculate_ema(df['close'], 50)
        df['vol_ma_20'] = df['volume'].rolling(20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_ma_20']
        df['rsi'] = self.analyzer.calculate_rsi(df['close'], 14)
        
        # Scan each candle
        trades = []
        in_trade = False
        
        for i in range(200, len(df) - 10):  # Need history, leave buffer
            if in_trade:
                continue
            
            # Create lookback window
            window = df.iloc[i-200:i+1].copy()
            
            # Analyze
            analysis = self.analyzer.analyze_timeframe(window)
            
            if 'error' in analysis:
                continue
            
            # Check signal
            if analysis['score'] >= min_score:
                entry_price = df.iloc[i]['close']
                entry_time = df.iloc[i]['timestamp']
                
                print(f"📊 SIGNAL at {entry_time}")
                print(f"   Score: {analysis['score']}")
                print(f"   Entry: ${entry_price:.8f}")
                print(f"   RSI: {analysis['rsi']:.1f}")
                print(f"   Volume: {analysis['avg_vol_ratio']:.2f}x")
                
                # Simulate trade
                trade_result = self.simulate_trade(
                    entry_price, i, df,
                    stop_loss_pct=5,
                    take_profit_pct=100
                )
                
                exit_time = df.iloc[trade_result['exit_idx']]['timestamp']
                
                print(f"   Exit: ${trade_result['exit_price']:.8f}")
                print(f"   Reason: {trade_result['exit_reason']}")
                print(f"   PnL: {trade_result['pnl_pct']:+.2f}%")
                print(f"   Duration: {trade_result['bars_held']} bars")
                print()
                
                trades.append({
                    'entry_time': entry_time,
                    'entry_price': entry_price,
                    'exit_time': exit_time,
                    'exit_price': trade_result['exit_price'],
                    'exit_reason': trade_result['exit_reason'],
                    'pnl_pct': trade_result['pnl_pct'],
                    'bars_held': trade_result['bars_held'],
                    'score': analysis['score']
                })
                
                in_trade = True
                # Skip ahead to avoid multiple entries
                continue
            
            in_trade = False
        
        # Calculate statistics
        if not trades:
            return {
                'symbol': symbol,
                'total_trades': 0,
                'message': 'No signals detected'
            }
        
        df_trades = pd.DataFrame(trades)
        
        winning_trades = len(df_trades[df_trades['pnl_pct'] > 0])
        losing_trades = len(df_trades[df_trades['pnl_pct'] <= 0])
        
        win_rate = (winning_trades / len(trades)) * 100
        avg_win = df_trades[df_trades['pnl_pct'] > 0]['pnl_pct'].mean() if winning_trades > 0 else 0
        avg_loss = df_trades[df_trades['pnl_pct'] <= 0]['pnl_pct'].mean() if losing_trades > 0 else 0
        total_pnl = df_trades['pnl_pct'].sum()
        avg_pnl = df_trades['pnl_pct'].mean()
        
        stats = {
            'symbol': symbol,
            'interval': interval,
            'days': days,
            'total_trades': len(trades),
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'total_pnl': total_pnl,
            'avg_pnl': avg_pnl,
            'max_win': df_trades['pnl_pct'].max(),
            'max_loss': df_trades['pnl_pct'].min(),
            'trades': trades
        }
        
        self.print_statistics(stats)
        
        return stats
    
    def print_statistics(self, stats: Dict):
        """Print backtest results"""
        print(f"\n{'='*60}")
        print("BACKTEST RESULTS")
        print(f"{'='*60}\n")
        
        print(f"Symbol: {stats['symbol']}")
        print(f"Period: {stats['days']} days on {stats['interval']}")
        print(f"\nTrade Statistics:")
        print(f"  Total Trades: {stats['total_trades']}")
        print(f"  Winning Trades: {stats['winning_trades']}")
        print(f"  Losing Trades: {stats['losing_trades']}")
        print(f"  Win Rate: {stats['win_rate']:.1f}%")
        
        print(f"\nPerformance:")
        print(f"  Average Win: {stats['avg_win']:+.2f}%")
        print(f"  Average Loss: {stats['avg_loss']:+.2f}%")
        print(f"  Average PnL: {stats['avg_pnl']:+.2f}%")
        print(f"  Total PnL: {stats['total_pnl']:+.2f}%")
        print(f"  Max Win: {stats['max_win']:+.2f}%")
        print(f"  Max Loss: {stats['max_loss']:+.2f}%")
        
        if stats['losing_trades'] > 0:
            profit_factor = abs(stats['avg_win'] * stats['winning_trades']) / abs(stats['avg_loss'] * stats['losing_trades'])
            print(f"  Profit Factor: {profit_factor:.2f}")
        
        print(f"\n{'='*60}\n")


async def main():
    parser = argparse.ArgumentParser(description='Backtest pump detection strategy')
    parser.add_argument('--symbol', type=str, default='SOLUSDT', help='Trading pair')
    parser.add_argument('--interval', type=str, default='1h', help='Timeframe')
    parser.add_argument('--days', type=int, default=30, help='Days to backtest')
    parser.add_argument('--min-score', type=int, default=60, help='Minimum score for entry')
    
    args = parser.parse_args()
    
    backtester = Backtester()
    await backtester.initialize()
    
    try:
        result = await backtester.backtest_symbol(
            args.symbol,
            args.interval,
            args.days,
            args.min_score
        )
        
        # Save results
        with open(f'backtest_{args.symbol}_{args.days}d.json', 'w') as f:
            json.dump(result, f, indent=2, default=str)
        
        print(f"Results saved to backtest_{args.symbol}_{args.days}d.json")
        
    finally:
        await backtester.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
