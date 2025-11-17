# trading_engine.py
"""
Claude AI Trading Decision Engine
Analyzes market data and predictions to generate buy/sell signals
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional
import logging
from db_config import get_price_history

class TradingEngine:
    """
    AI-powered trading decision engine that analyzes:
    - Price predictions from LSTM model
    - Historical price patterns
    - Volatility and momentum indicators
    - Risk/reward ratios
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.min_confidence = 0.65
        self.min_price_movement = 0.00005  # Minimum price movement to consider
        self.risk_reward_ratio = 1.5  # Minimum risk/reward ratio

    def calculate_rsi(self, prices: np.ndarray, period: int = 14) -> float:
        """Calculate Relative Strength Index"""
        if len(prices) < period + 1:
            return 50.0  # Neutral RSI

        deltas = np.diff(prices)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)

        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])

        if avg_loss == 0:
            return 100.0

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def calculate_macd(self, prices: np.ndarray) -> Tuple[float, float]:
        """Calculate MACD (Moving Average Convergence Divergence)"""
        if len(prices) < 26:
            return 0.0, 0.0

        ema_12 = pd.Series(prices).ewm(span=12, adjust=False).mean().iloc[-1]
        ema_26 = pd.Series(prices).ewm(span=26, adjust=False).mean().iloc[-1]
        macd = ema_12 - ema_26
        signal = pd.Series(prices).ewm(span=9, adjust=False).mean().iloc[-1]

        return macd, signal

    def calculate_bollinger_bands(self, prices: np.ndarray, period: int = 20, std_dev: float = 2.0) -> Tuple[float, float, float]:
        """Calculate Bollinger Bands"""
        if len(prices) < period:
            return 0.0, 0.0, 0.0

        sma = np.mean(prices[-period:])
        std = np.std(prices[-period:])
        upper_band = sma + (std_dev * std)
        lower_band = sma - (std_dev * std)

        return upper_band, sma, lower_band

    def analyze_market_conditions(self) -> Dict:
        """Analyze current market conditions using technical indicators"""
        try:
            # Get recent price history
            history = get_price_history(limit=100)
            if not history or len(history) < 30:
                return {
                    'ready': False,
                    'reason': 'Insufficient historical data'
                }

            prices = np.array([float(record['price']) for record in reversed(history)])
            current_price = prices[-1]

            # Calculate technical indicators
            rsi = self.calculate_rsi(prices)
            macd, macd_signal = self.calculate_macd(prices)
            upper_bb, middle_bb, lower_bb = self.calculate_bollinger_bands(prices)

            # Calculate volatility
            returns = np.diff(prices) / prices[:-1]
            volatility = np.std(returns) * 100

            # Calculate momentum
            momentum = (current_price - prices[-20]) / prices[-20] * 100

            # Determine market conditions
            conditions = {
                'ready': True,
                'current_price': float(current_price),
                'rsi': float(rsi),
                'macd': float(macd),
                'macd_signal': float(macd_signal),
                'upper_bb': float(upper_bb),
                'middle_bb': float(middle_bb),
                'lower_bb': float(lower_bb),
                'volatility': float(volatility),
                'momentum': float(momentum),
                'trend': 'bullish' if momentum > 0 else 'bearish',
                'overbought': rsi > 70,
                'oversold': rsi < 30,
                'timestamp': datetime.now().isoformat()
            }

            return conditions

        except Exception as e:
            self.logger.error(f"Error analyzing market conditions: {str(e)}")
            return {'ready': False, 'reason': str(e)}

    def generate_signal(self, predictions: Dict, market_conditions: Dict) -> Dict:
        """
        Generate trading signal based on predictions and market analysis

        Returns:
            {
                'action': 'buy' | 'sell' | 'hold',
                'confidence': float (0-1),
                'reason': str,
                'target_price': float,
                'stop_loss': float,
                'take_profit': float,
                'risk_reward': float
            }
        """
        try:
            if not market_conditions.get('ready'):
                return {
                    'action': 'hold',
                    'confidence': 0.0,
                    'reason': market_conditions.get('reason', 'Market conditions not ready'),
                    'target_price': None,
                    'stop_loss': None,
                    'take_profit': None,
                    'risk_reward': None
                }

            # Extract data
            current_price = market_conditions['current_price']
            predicted_prices = predictions.get('predictions', [])
            pred_confidence = predictions.get('confidence', [])

            if not predicted_prices or not pred_confidence:
                return {
                    'action': 'hold',
                    'confidence': 0.0,
                    'reason': 'No predictions available',
                    'target_price': None,
                    'stop_loss': None,
                    'take_profit': None,
                    'risk_reward': None
                }

            # Calculate average predicted price and confidence
            avg_prediction = np.mean(predicted_prices)
            avg_confidence = np.mean(pred_confidence)

            # Calculate expected price movement
            price_movement = (avg_prediction - current_price) / current_price
            price_movement_pct = price_movement * 100

            # Initialize signal
            signal = {
                'action': 'hold',
                'confidence': 0.0,
                'reason': '',
                'target_price': float(avg_prediction),
                'current_price': float(current_price),
                'expected_movement': float(price_movement_pct),
                'stop_loss': None,
                'take_profit': None,
                'risk_reward': None
            }

            # Decision logic combining ML predictions and technical analysis
            reasons = []

            # 1. Check prediction confidence
            if avg_confidence < self.min_confidence:
                signal['reason'] = f'Low prediction confidence ({avg_confidence:.1%})'
                return signal

            # 2. Check minimum price movement
            if abs(price_movement) < self.min_price_movement:
                signal['reason'] = f'Insufficient expected movement ({price_movement_pct:.3f}%)'
                return signal

            # 3. Analyze trend direction
            bullish_score = 0
            bearish_score = 0

            # Prediction suggests upward movement
            if price_movement > 0:
                bullish_score += 3
                reasons.append('Prediction indicates price increase')
            else:
                bearish_score += 3
                reasons.append('Prediction indicates price decrease')

            # RSI analysis
            rsi = market_conditions['rsi']
            if rsi < 30:
                bullish_score += 2
                reasons.append('RSI oversold (bullish)')
            elif rsi > 70:
                bearish_score += 2
                reasons.append('RSI overbought (bearish)')

            # MACD analysis
            if market_conditions['macd'] > market_conditions['macd_signal']:
                bullish_score += 1
                reasons.append('MACD bullish crossover')
            else:
                bearish_score += 1
                reasons.append('MACD bearish crossover')

            # Bollinger Bands analysis
            if current_price < market_conditions['lower_bb']:
                bullish_score += 2
                reasons.append('Price below lower Bollinger Band (potential bounce)')
            elif current_price > market_conditions['upper_bb']:
                bearish_score += 2
                reasons.append('Price above upper Bollinger Band (potential reversal)')

            # Momentum analysis
            if market_conditions['momentum'] > 0.01:
                bullish_score += 1
            elif market_conditions['momentum'] < -0.01:
                bearish_score += 1

            # 4. Make decision
            if bullish_score > bearish_score and price_movement > 0:
                signal['action'] = 'buy'
                signal['confidence'] = min(avg_confidence * (bullish_score / (bullish_score + bearish_score)), 0.95)
                signal['stop_loss'] = current_price * 0.9995  # 0.05% stop loss
                signal['take_profit'] = current_price * 1.0015  # 0.15% take profit
                signal['risk_reward'] = (signal['take_profit'] - current_price) / (current_price - signal['stop_loss'])

            elif bearish_score > bullish_score and price_movement < 0:
                signal['action'] = 'sell'
                signal['confidence'] = min(avg_confidence * (bearish_score / (bullish_score + bearish_score)), 0.95)
                signal['stop_loss'] = current_price * 1.0005  # 0.05% stop loss
                signal['take_profit'] = current_price * 0.9985  # 0.15% take profit
                signal['risk_reward'] = (current_price - signal['take_profit']) / (signal['stop_loss'] - current_price)

            else:
                signal['action'] = 'hold'
                signal['confidence'] = avg_confidence * 0.5
                reasons.append('Mixed signals, waiting for clearer opportunity')

            signal['reason'] = ' | '.join(reasons[:3])  # Top 3 reasons

            # Final confidence adjustment based on volatility
            volatility_factor = 1.0 - min(market_conditions['volatility'] / 10, 0.3)
            signal['confidence'] *= volatility_factor

            self.logger.info(f"Signal: {signal['action'].upper()} | Confidence: {signal['confidence']:.1%} | {signal['reason']}")

            return signal

        except Exception as e:
            self.logger.error(f"Error generating signal: {str(e)}")
            return {
                'action': 'hold',
                'confidence': 0.0,
                'reason': f'Error: {str(e)}',
                'target_price': None,
                'stop_loss': None,
                'take_profit': None,
                'risk_reward': None
            }

    def get_full_analysis(self, predictions: Dict) -> Dict:
        """Get complete market analysis and trading signal"""
        market_conditions = self.analyze_market_conditions()
        signal = self.generate_signal(predictions, market_conditions)

        return {
            'signal': signal,
            'market_conditions': market_conditions,
            'timestamp': datetime.now().isoformat()
        }


if __name__ == "__main__":
    # Test the trading engine
    logging.basicConfig(level=logging.INFO)
    engine = TradingEngine()

    # Mock predictions for testing
    mock_predictions = {
        'predictions': [1.08547, 1.08551, 1.08555, 1.08558],
        'confidence': [0.75, 0.78, 0.76, 0.74],
        'trend': 'up'
    }

    analysis = engine.get_full_analysis(mock_predictions)

    print("\n=== Trading Analysis ===")
    print(f"Action: {analysis['signal']['action'].upper()}")
    print(f"Confidence: {analysis['signal']['confidence']:.1%}")
    print(f"Reason: {analysis['signal']['reason']}")

    if analysis['market_conditions'].get('ready'):
        print(f"\nMarket Conditions:")
        print(f"  RSI: {analysis['market_conditions']['rsi']:.1f}")
        print(f"  Trend: {analysis['market_conditions']['trend']}")
        print(f"  Volatility: {analysis['market_conditions']['volatility']:.3f}%")
