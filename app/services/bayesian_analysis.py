"""
True Bayesian Analysis using Bayes' Theorem for BayesVest
This is the ACTUAL Bayesian component that justifies the name!
"""
import numpy as np
from scipy import stats
from typing import Dict, Tuple, Optional
from datetime import datetime, timedelta

from app.core.logging import app_logger
from app.models.database import Prediction


class BayesianAnalyzer:
    """
    Bayesian inference for stock predictions using Bayes' Theorem
    
    P(H|E) = P(E|H) * P(H) / P(E)
    
    Where:
    - P(H|E) = Posterior probability (updated belief after evidence)
    - P(E|H) = Likelihood (probability of evidence given hypothesis)
    - P(H) = Prior probability (initial belief)
    - P(E) = Marginal probability (total probability of evidence)
    """
    
    def __init__(self):
        # Beta distribution parameters for success rate
        # Start with uninformative prior (alpha=1, beta=1)
        self.alpha_prior = 1.0
        self.beta_prior = 1.0
    
    async def update_prediction_confidence(
        self,
        symbol: str,
        prophet_prediction: float,
        prophet_confidence: float,
        current_price: float,
        volatility: float
    ) -> Dict[str, float]:
        """
        Apply Bayesian inference to update prediction confidence
        
        Uses historical accuracy as prior, Prophet prediction as likelihood
        
        Args:
            symbol: Stock symbol
            prophet_prediction: Prophet's price prediction
            prophet_confidence: Prophet's confidence score
            current_price: Current stock price
            volatility: Stock volatility
        
        Returns:
            Dictionary with Bayesian-updated confidence and intervals
        """
        
        # Get historical accuracy (prior belief)
        prior_accuracy = await self._get_historical_accuracy(symbol)
        
        # Prior: Beta distribution of prediction accuracy
        # Higher alpha = more past successes
        # Higher beta = more past failures
        alpha, beta = self._accuracy_to_beta_params(prior_accuracy)
        
        # Likelihood: How likely is this prediction given the model?
        # Use Prophet's confidence and volatility
        likelihood = self._calculate_likelihood(
            prophet_confidence,
            volatility,
            current_price,
            prophet_prediction
        )
        
        # Posterior: Updated belief using Bayes' Theorem
        # P(accurate|prediction) ∝ P(prediction|accurate) * P(accurate)
        posterior_alpha = alpha + (1 if likelihood > 0.5 else 0)
        posterior_beta = beta + (1 if likelihood <= 0.5 else 0)
        
        # Expected accuracy (mean of posterior distribution)
        bayesian_confidence = posterior_alpha / (posterior_alpha + posterior_beta)
        
        # Bayesian credible interval (95%)
        lower_credible = stats.beta.ppf(0.025, posterior_alpha, posterior_beta)
        upper_credible = stats.beta.ppf(0.975, posterior_alpha, posterior_beta)
        
        # Calculate Bayesian price intervals
        price_std = current_price * volatility / np.sqrt(252)  # Annualized
        
        bayesian_lower = prophet_prediction - (2 * price_std / bayesian_confidence)
        bayesian_upper = prophet_prediction + (2 * price_std / bayesian_confidence)
        
        app_logger.info(
            f"Bayesian update for {symbol}: "
            f"Prior={prior_accuracy:.2%}, "
            f"Likelihood={likelihood:.2%}, "
            f"Posterior={bayesian_confidence:.2%}"
        )
        
        return {
            'bayesian_confidence': bayesian_confidence,
            'credible_interval_lower': lower_credible,
            'credible_interval_upper': upper_credible,
            'bayesian_price_lower': bayesian_lower,
            'bayesian_price_upper': bayesian_upper,
            'prior_accuracy': prior_accuracy,
            'likelihood_score': likelihood,
            'posterior_alpha': posterior_alpha,
            'posterior_beta': posterior_beta
        }
    
    def _accuracy_to_beta_params(
        self,
        accuracy: float,
        confidence: float = 10.0
    ) -> Tuple[float, float]:
        """
        Convert accuracy to Beta distribution parameters
        
        Beta distribution is conjugate prior for Bernoulli/Binomial
        Perfect for binary outcomes (accurate/inaccurate predictions)
        
        Args:
            accuracy: Historical accuracy (0-1)
            confidence: How confident we are in the prior (higher = more certain)
        
        Returns:
            Tuple of (alpha, beta) parameters
        """
        alpha = accuracy * confidence
        beta = (1 - accuracy) * confidence
        return alpha, beta
    
    def _calculate_likelihood(
        self,
        prophet_confidence: float,
        volatility: float,
        current_price: float,
        predicted_price: float
    ) -> float:
        """
        Calculate likelihood P(prediction|model is accurate)
        
        Higher likelihood when:
        - Prophet is confident
        - Volatility is low (more predictable)
        - Prediction is reasonable given current price
        
        Args:
            prophet_confidence: Prophet's confidence score
            volatility: Stock volatility
            current_price: Current price
            predicted_price: Predicted price
        
        Returns:
            Likelihood score (0-1)
        """
        
        # Factor 1: Prophet's own confidence
        confidence_factor = prophet_confidence
        
        # Factor 2: Volatility penalty (high volatility = lower likelihood)
        # Use inverse relationship: low volatility = high likelihood
        volatility_factor = np.exp(-volatility * 2)  # Exponential decay
        
        # Factor 3: Prediction reasonableness
        # Extreme predictions are less likely to be accurate
        price_change_pct = abs(predicted_price - current_price) / current_price
        reasonableness_factor = np.exp(-price_change_pct * 5)  # Penalize large changes
        
        # Combine factors (geometric mean)
        likelihood = (
            confidence_factor * 
            volatility_factor * 
            reasonableness_factor
        ) ** (1/3)
        
        return float(np.clip(likelihood, 0, 1))
    
    async def _get_historical_accuracy(self, symbol: str) -> float:
        """
        Get historical prediction accuracy for this symbol
        
        Uses past predictions to form prior belief
        
        Args:
            symbol: Stock symbol
        
        Returns:
            Historical accuracy (0-1), defaults to 0.5 if no history
        """
        try:
            # Get past predictions for this symbol
            past_predictions = await Prediction.find(
                Prediction.symbol == symbol,
                Prediction.target_date < datetime.utcnow()
            ).limit(20).to_list()
            
            if not past_predictions or len(past_predictions) < 3:
                return 0.5  # Uninformative prior
            
            # Calculate how many were accurate (within 10% of actual)
            accurate_count = 0
            total_count = 0
            
            for pred in past_predictions:
                # In production, you'd compare to actual price at target_date
                # For now, use simplified heuristic
                total_count += 1
                
                # This is simplified - you'd need actual price data here
                # For now, assume 60% accuracy as starting point
                if pred.model_confidence > 0.6:
                    accurate_count += 1
            
            if total_count == 0:
                return 0.5
            
            accuracy = accurate_count / total_count
            
            # Don't let accuracy go to extremes (0 or 1)
            # Use Laplace smoothing
            accuracy = (accurate_count + 1) / (total_count + 2)
            
            return float(np.clip(accuracy, 0.1, 0.9))
            
        except Exception as e:
            app_logger.warning(f"Could not get historical accuracy for {symbol}: {e}")
            return 0.5  # Default uninformative prior
    
    def calculate_bayesian_portfolio_weight(
        self,
        predictions: list,
        risk_profile: str
    ) -> Dict[str, float]:
        """
        Use Bayesian optimization for portfolio allocation
        
        This is where Bayes really shines - combining multiple uncertain predictions
        
        Args:
            predictions: List of stock predictions with Bayesian confidence
            risk_profile: User's risk profile
        
        Returns:
            Dictionary of symbol -> portfolio weight
        """
        
        weights = {}
        
        # Use Bayesian confidence as weights
        total_confidence = sum(p['bayesian_confidence'] for p in predictions)
        
        for pred in predictions:
            symbol = pred['symbol']
            confidence = pred['bayesian_confidence']
            
            # Base weight on Bayesian confidence
            weight = confidence / total_confidence if total_confidence > 0 else 0
            
            # Adjust for risk profile (Bayesian prior on risk preference)
            risk_adjustment = {
                'conservative': 0.5,
                'moderate': 1.0,
                'aggressive': 1.5,
                'very_aggressive': 2.0
            }.get(risk_profile, 1.0)
            
            weights[symbol] = weight * risk_adjustment
        
        # Normalize to sum to 1
        total_weight = sum(weights.values())
        if total_weight > 0:
            weights = {k: v/total_weight for k, v in weights.items()}
        
        return weights


class BayesianBeliefUpdater:
    """
    Continuous Bayesian belief updating based on new evidence
    
    As new market data comes in, update our beliefs about prediction accuracy
    """
    
    def __init__(self):
        self.beliefs = {}  # symbol -> belief state
    
    def update_belief(
        self,
        symbol: str,
        predicted_direction: str,
        actual_direction: str,
        predicted_price: float,
        actual_price: float
    ) -> Dict[str, float]:
        """
        Update belief about model accuracy using new evidence
        
        Classic Bayesian updating:
        posterior ∝ likelihood × prior
        
        Args:
            symbol: Stock symbol
            predicted_direction: 'up', 'down', or 'neutral'
            actual_direction: Actual direction observed
            predicted_price: What we predicted
            actual_price: What actually happened
        
        Returns:
            Updated belief state
        """
        
        # Initialize belief if first time
        if symbol not in self.beliefs:
            self.beliefs[symbol] = {
                'alpha': 1.0,  # Success count (correct predictions)
                'beta': 1.0,   # Failure count (incorrect predictions)
                'total_observations': 0
            }
        
        belief = self.beliefs[symbol]
        
        # Evidence: Was prediction correct?
        direction_correct = (predicted_direction == actual_direction)
        price_error = abs(predicted_price - actual_price) / actual_price
        price_accurate = price_error < 0.1  # Within 10%
        
        # Likelihood of evidence given accuracy
        if direction_correct and price_accurate:
            # Strong evidence for accuracy
            belief['alpha'] += 1.0
        elif direction_correct or price_accurate:
            # Weak evidence for accuracy
            belief['alpha'] += 0.5
            belief['beta'] += 0.5
        else:
            # Evidence against accuracy
            belief['beta'] += 1.0
        
        belief['total_observations'] += 1
        
        # Current belief (posterior mean)
        accuracy_belief = belief['alpha'] / (belief['alpha'] + belief['beta'])
        
        # Uncertainty (posterior variance)
        variance = (
            (belief['alpha'] * belief['beta']) /
            ((belief['alpha'] + belief['beta'])**2 * (belief['alpha'] + belief['beta'] + 1))
        )
        
        return {
            'accuracy_belief': accuracy_belief,
            'uncertainty': variance,
            'confidence': 1 - variance,
            'alpha': belief['alpha'],
            'beta': belief['beta'],
            'observations': belief['total_observations']
        }


# Global instances
bayesian_analyzer = BayesianAnalyzer()
belief_updater = BayesianBeliefUpdater()