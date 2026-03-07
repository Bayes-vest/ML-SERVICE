"""
Investment recommendation engine with risk-adjusted advice
"""
from datetime import datetime, timedelta
from typing import Dict, Optional

from app.core.config import settings
from app.core.logging import app_logger
from app.models.database import Recommendation
from app.schemas.predictions import (
    RiskProfile,
    RecommendationType,
    DirectionType
)


class RecommendationEngine:
    """Generate risk-adjusted investment recommendations"""
    
    def __init__(self):
        self.risk_profiles = settings.RISK_PROFILES
    
    def get_risk_parameters(self, risk_profile: RiskProfile) -> Dict:
        """
        Get risk parameters for a profile
        
        Args:
            risk_profile: User's risk profile
        
        Returns:
            Dictionary of risk parameters
        """
        profile_key = risk_profile.value
        return self.risk_profiles.get(profile_key, self.risk_profiles['moderate'])
    
    def generate_recommendation(
        self,
        prediction_data: Dict,
        risk_profile: RiskProfile,
        db=None,  # Not used for MongoDB but kept for compatibility
        persona: Dict = None
    ) -> Dict:
        """
        Generate investment recommendation based on prediction and risk profile
        
        Args:
            prediction_data: Prediction dictionary from prediction engine
            risk_profile: User's risk profile
            db: Database session (not used with MongoDB)
            persona: Deep profiling factors like age, salary, etc.
        
        Returns:
            Recommendation dictionary
        """
        if persona is None:
            persona = {}
        try:
            # Get risk parameters
            risk_params = self.get_risk_parameters(risk_profile)
            
            # Extract prediction data
            symbol = prediction_data['symbol']
            current_price = prediction_data['current_price']
            predicted_price = prediction_data['predicted_price']
            direction = prediction_data['direction']
            direction_confidence = prediction_data['direction_confidence']
            model_confidence = prediction_data['model_confidence']
            indicators = prediction_data['indicators']
            
            # Calculate expected return
            expected_return = (predicted_price - current_price) / current_price
            
            # Get volatility
            volatility = indicators.get('volatility', 0.25)
            
            # Determine action based on multiple factors
            action, action_confidence, reasoning, factors = self._determine_action(
                direction=direction,
                direction_confidence=direction_confidence,
                model_confidence=model_confidence,
                expected_return=expected_return,
                volatility=volatility,
                indicators=indicators,
                risk_params=risk_params,
                prediction_data=prediction_data  # Pass full prediction data
            )
            
            # Calculate position size
            position_size = self._calculate_position_size(
                action=action,
                action_confidence=action_confidence,
                volatility=volatility,
                risk_params=risk_params
            )
            
            # Recommendation validity period (shorter for volatile stocks)
            validity_days = 7 if volatility > 0.3 else 14
            
            # Get Bayesian confidence for beginner explanation
            bayesian_conf = prediction_data.get('bayesian_confidence', action_confidence) if prediction_data else action_confidence
            
            # Generate beginner-friendly explanation
            beginner_explanation = self._generate_beginner_explanation(
                action=action,
                confidence=action_confidence,
                position_size=position_size,
                expected_return=expected_return,
                bayesian_confidence=bayesian_conf,
                factors=factors,
                symbol=symbol,
                persona=persona
            )
            
            recommendation = {
                'action': action,
                'confidence': action_confidence,
                'position_size': position_size,
                'reasoning': reasoning,
                'factors': factors,
                'valid_from': datetime.utcnow(),
                'valid_until': datetime.utcnow() + timedelta(days=validity_days),
                'beginner_explanation': beginner_explanation
            }
            
            app_logger.info(
                f"Generated {action.value} recommendation for {symbol} "
                f"with {action_confidence:.2%} confidence"
            )
            
            return recommendation
            
        except Exception as e:
            app_logger.error(f"Error generating recommendation: {e}")
            return self._get_default_recommendation()
    
    def _determine_action(
        self,
        direction: str,
        direction_confidence: float,
        model_confidence: float,
        expected_return: float,
        volatility: float,
        indicators: Dict,
        risk_params: Dict,
        prediction_data: Dict = None
    ) -> tuple:
        """Determine investment action with reasoning"""
        
        factors = {
            'direction': direction,
            'direction_confidence': direction_confidence,
            'model_confidence': model_confidence,
            'expected_return': expected_return,
            'volatility': volatility,
            'rsi': indicators.get('rsi', 50),
            'momentum': indicators.get('momentum_score', 0),
            'trend': self._get_trend_from_indicators(indicators)
        }
        
        # Use Bayesian confidence if available, otherwise use model confidence
        if prediction_data:
            bayesian_confidence = prediction_data.get('bayesian_confidence', model_confidence)
            factors['bayesian_confidence'] = bayesian_confidence
            factors['prior_accuracy'] = prediction_data.get('prior_accuracy', 0.5)
            factors['likelihood_score'] = prediction_data.get('likelihood_score', 0.5)
        else:
            bayesian_confidence = model_confidence
        
        # Combined confidence score (use Bayesian if available)
        combined_confidence = (direction_confidence + bayesian_confidence) / 2
        
        # Risk-adjusted thresholds
        min_confidence = risk_params['min_confidence']
        volatility_threshold = risk_params['volatility_threshold']
        
        # Decision logic
        reasons = []
        
        # Check if confidence meets minimum threshold
        if combined_confidence < min_confidence:
            reasons.append(f"Low prediction confidence ({combined_confidence:.1%})")
            return RecommendationType.HOLD, combined_confidence, '; '.join(reasons), factors
        
        # Check if volatility is acceptable for risk profile
        if volatility > volatility_threshold:
            reasons.append(
                f"High volatility ({volatility:.1%}) exceeds "
                f"risk threshold ({volatility_threshold:.1%})"
            )
            if expected_return < 0:
                return RecommendationType.SELL, combined_confidence, '; '.join(reasons), factors
            else:
                return RecommendationType.HOLD, combined_confidence, '; '.join(reasons), factors
        
        # Analyze direction and return
        if direction == DirectionType.UP.value and expected_return > 0.05:
            # Significant upward movement expected
            if combined_confidence > 0.7 and volatility < volatility_threshold * 0.7:
                reasons.append(f"Strong buy signal: {expected_return:.1%} expected return")
                return RecommendationType.STRONG_BUY, combined_confidence, '; '.join(reasons), factors
            else:
                reasons.append(f"Positive outlook: {expected_return:.1%} expected return")
                return RecommendationType.BUY, combined_confidence, '; '.join(reasons), factors
        
        elif direction == DirectionType.DOWN.value and expected_return < -0.05:
            # Significant downward movement expected
            if combined_confidence > 0.7:
                reasons.append(f"Strong sell signal: {expected_return:.1%} expected decline")
                return RecommendationType.STRONG_SELL, combined_confidence, '; '.join(reasons), factors
            else:
                reasons.append(f"Negative outlook: {expected_return:.1%} expected decline")
                return RecommendationType.SELL, combined_confidence, '; '.join(reasons), factors
        
        elif direction == DirectionType.UP.value and expected_return > 0.02:
            # Moderate upward movement
            reasons.append(f"Moderate buy signal: {expected_return:.1%} expected return")
            return RecommendationType.BUY, combined_confidence, '; '.join(reasons), factors
        
        elif direction == DirectionType.DOWN.value and expected_return < -0.02:
            # Moderate downward movement
            reasons.append(f"Moderate sell signal: {expected_return:.1%} expected decline")
            return RecommendationType.SELL, combined_confidence, '; '.join(reasons), factors
        
        else:
            # Neutral or small movements
            reasons.append("Minimal price movement expected; maintain current position")
            return RecommendationType.HOLD, combined_confidence, '; '.join(reasons), factors
    
    def _calculate_position_size(
        self,
        action: RecommendationType,
        action_confidence: float,
        volatility: float,
        risk_params: Dict
    ) -> float:
        """
        Calculate recommended position size as percentage of portfolio
        
        Args:
            action: Recommended action
            action_confidence: Confidence in the action
            volatility: Stock volatility
            risk_params: Risk parameters
        
        Returns:
            Position size (0-1, as fraction of portfolio)
        """
        # Don't recommend position sizes for sell/hold
        if action in [RecommendationType.SELL, RecommendationType.STRONG_SELL, RecommendationType.HOLD]:
            return 0.0
        
        # Base position size from risk profile
        max_position = risk_params['max_position_size']
        
        # Adjust for confidence
        confidence_factor = action_confidence
        
        # Adjust for volatility (lower position for higher volatility)
        volatility_factor = max(0.5, 1 - (volatility / 0.5))
        
        # Calculate final position size
        position_size = max_position * confidence_factor * volatility_factor
        
        # Ensure minimum viable position if buying
        if action in [RecommendationType.BUY, RecommendationType.STRONG_BUY]:
            position_size = max(position_size, 0.05)  # At least 5%
        
        return round(position_size, 3)
    
    def _get_trend_from_indicators(self, indicators: Dict) -> str:
        """Get overall trend from technical indicators"""
        rsi = indicators.get('rsi', 50)
        momentum = indicators.get('momentum_score', 0)
        ma_20 = indicators.get('moving_avg_20', 0)
        ma_50 = indicators.get('moving_avg_50', 0)
        
        bullish_signals = 0
        bearish_signals = 0
        
        if rsi < 30:
            bullish_signals += 1
        elif rsi > 70:
            bearish_signals += 1
        
        if momentum > 0.3:
            bullish_signals += 1
        elif momentum < -0.3:
            bearish_signals += 1
        
        if ma_20 > ma_50:
            bullish_signals += 1
        elif ma_20 < ma_50:
            bearish_signals += 1
        
        if bullish_signals > bearish_signals:
            return "bullish"
        elif bearish_signals > bullish_signals:
            return "bearish"
        else:
            return "neutral"
    
    def _get_default_recommendation(self) -> Dict:
        """Get default hold recommendation for errors"""
        return {
            'action': RecommendationType.HOLD,
            'confidence': 0.5,
            'position_size': 0.0,
            'reasoning': "Insufficient data for confident recommendation",
            'factors': {},
            'valid_from': datetime.utcnow(),
            'valid_until': datetime.utcnow() + timedelta(days=7),
            'beginner_explanation': self._generate_beginner_explanation(
                RecommendationType.HOLD, 0.5, 0.0, 0.0, 0.0, {}, "unknown"
            )
        }
    
    def _generate_beginner_explanation(
        self,
        action: RecommendationType,
        confidence: float,
        position_size: float,
        expected_return: float,
        bayesian_confidence: float,
        factors: Dict,
        symbol: str,
        persona: Dict = None
    ) -> Dict:
        """
        Generate beginner-friendly explanation for users without trading experience
        
        Returns plain-English advice that anyone can understand
        """
        
        # Action explanation in simple terms
        action_explanations = {
            RecommendationType.STRONG_BUY: {
                "emoji": "🟢",
                "title": "STRONG BUY - Great opportunity!",
                "simple": f"Our AI thinks {symbol} is a great investment right now.",
                "what_it_means": "The model sees strong signals that this stock will likely go UP in price."
            },
            RecommendationType.BUY: {
                "emoji": "🟡",
                "title": "BUY - Looks promising",
                "simple": f"Our AI thinks {symbol} could be a good investment.",
                "what_it_means": "The model sees some positive signals, but it's not super confident."
            },
            RecommendationType.HOLD: {
                "emoji": "⏸️",
                "title": "HOLD - Wait and see",
                "simple": f"Our AI isn't sure about {symbol} right now.",
                "what_it_means": "The signals are mixed. Wait to see where the market moves before making any big decisions."
            },
            RecommendationType.SELL: {
                "emoji": "🟠",
                "title": "SELL - Consider selling",
                "simple": f"Our AI thinks {symbol} might go down.",
                "what_it_means": "The model sees some warning signs. You might want to sell or avoid buying."
            },
            RecommendationType.STRONG_SELL: {
                "emoji": "🔴",
                "title": "STRONG SELL - Avoid!",
                "simple": f"Our AI strongly advises against buying {symbol} now.",
                "what_it_means": "The model sees strong signals that this stock will likely go DOWN in price."
            }
        }
        
        action_info = action_explanations.get(action, action_explanations[RecommendationType.HOLD])
        
        # Expected return in simple terms
        if expected_return > 0.05:
            return_text = f"could go UP by about {abs(expected_return):.1%}"
        elif expected_return < -0.05:
            return_text = f"could go DOWN by about {abs(expected_return):.1%}"
        elif expected_return > 0:
            return_text = f"might go up a tiny bit ({expected_return:.1%})"
        elif expected_return < 0:
            return_text = f"might go down a tiny bit ({abs(expected_return):.1%})"
        else:
            return_text = "is expected to stay about the same"
        
        # Confidence explanation
        if bayesian_confidence >= 0.7:
            confidence_text = "HIGH - Our AI is pretty confident about this prediction"
            confidence_emoji = "✅"
        elif bayesian_confidence >= 0.5:
            confidence_text = "MEDIUM - Our AI is somewhat confident"
            confidence_emoji = "⚠️"
        else:
            confidence_text = "LOW - Our AI isn't very sure about this"
            confidence_emoji = "❓"
        
        # Position size in simple terms
        if position_size > 0:
            if position_size >= 0.2:
                size_text = f"You could invest up to {position_size:.0%} of your money"
            else:
                size_text = f"Consider investing a small amount ({position_size:.0%} of your budget)"
        else:
            size_text = "We don't recommend investing in this right now"
        
        # What to do next
        if action in [RecommendationType.STRONG_SELL, RecommendationType.SELL]:
            next_steps = [
                "🔍 Look at other stocks that might be better",
                "⏰ Wait for better market conditions",
                "📚 Keep learning about investing while you wait"
            ]
        elif action in [RecommendationType.STRONG_BUY, RecommendationType.BUY]:
            next_steps = [
                f"💰 Consider buying some {symbol} shares",
                "📊 Start with a small amount you can afford to lose",
                "👀 Keep checking back for updates"
            ]
        else:
            next_steps = [
                "⏳ Keep this stock on your watchlist",
                "📈 Wait for clearer signals",
                "🔍 Explore other investment options"
            ]
        
        
        # Deep Personalization Additions
        if persona:
            age = persona.get('age_range', '').lower()
            salary = persona.get('salary_range', '').lower()
            risk_ability = persona.get('risk_ability', '').lower()
            
            # Adjust advice based on age/salary
            if '18-24' in age or 'student' in age:
                size_text += " (Since you're young, even small amounts compound massively over time!)."
            
            if 'conservative' in risk_ability or 'scared' in risk_ability:
                risk_warning = f"⚠️ As someone who mapped their risk ability as {risk_ability}, remember this can go down as well. Start very small if you proceed."
        
        return {
            "emoji": action_info["emoji"],
            "title": action_info["title"],
            "simple_explanation": action_info["simple"],
            "what_it_means": action_info["what_it_means"],
            "price_prediction": f"We think {symbol} {return_text} in the next 30 days.",
            "confidence_level": confidence_text,
            "confidence_emoji": confidence_emoji,
            "money_advice": size_text,
            "next_steps": next_steps,
            "risk_warning": risk_warning,
            "disclaimer": "🚨 This is NOT financial advice. This is an AI learning tool. always do your own research!"
        }

    
    async def save_recommendation(
        self,
        prediction_id: str,
        symbol: str,
        recommendation_data: Dict,
        risk_profile: RiskProfile
    ) -> Optional[str]:
        """
        Save recommendation to MongoDB
        
        Args:
            prediction_id: Related prediction ID
            symbol: Stock symbol
            recommendation_data: Recommendation dictionary
            risk_profile: User's risk profile
        
        Returns:
            Recommendation ID or None if failed
        """
        try:
            recommendation = Recommendation(
                prediction_id=prediction_id,
                symbol=symbol,
                risk_profile=risk_profile.value,
                action=recommendation_data['action'],
                confidence=recommendation_data['confidence'],
                position_size=recommendation_data['position_size'],
                reasoning=recommendation_data['reasoning'],
                factors=recommendation_data['factors'],
                valid_from=recommendation_data['valid_from'],
                valid_until=recommendation_data['valid_until']
            )
            
            await recommendation.insert()
            
            app_logger.info(f"Saved recommendation for {symbol} with ID {recommendation.id}")
            return str(recommendation.id)
            
        except Exception as e:
            app_logger.error(f"Error saving recommendation: {e}")
            return None


# Global recommendation engine instance
recommendation_engine = RecommendationEngine()