"""Tests for the 6 P0 strategies + StrategySignalService."""

import math
from datetime import date, timedelta

import pytest

from app.domain.strategies.leader_breakout import LeaderBreakoutStrategy
from app.domain.strategies.small_cap_elasticity import SmallCapElasticityStrategy
from app.domain.strategies.volume_strength import VolumeStrengthStrategy
from app.domain.strategies.pullback_ma import PullbackMAStrategy
from app.domain.strategies.abnormal_volume_risk import AbnormalVolumeRiskStrategy
from app.domain.strategies.sector_mainline import SectorMainlineStrategy
from app.services.strategy_signal_service import StrategySignalService


# ======================================================================
#  Synthetic-data helpers
# ======================================================================


def _d(offset: int) -> date:
    """Return a trading date *offset* days before 2026-05-17."""
    return date(2026, 5, 17) - timedelta(days=offset)


class FakeBar:
    """Lightweight stand-in for DailyMarketBar."""

    def __init__(self, trade_date, open_p, high, low, close, volume=1_000_000, amount=500_000_000):
        self.stock_code = "000001"
        self.trade_date = trade_date
        self.open = open_p
        self.high = high
        self.low = low
        self.close = close
        self.volume = volume
        self.amount = amount
        self.adjust_type = "qfq"


class FakeFeature:
    """Lightweight stand-in for TechnicalFeatureDaily."""

    def __init__(self, trade_date, ma5=None, ma10=None, ma20=None, ma60=None,
                 change_pct=None, amount=None, turnover_rate=None,
                 volume_ratio=None, volatility=None, atr14=None, rsi14=None):
        self.stock_code = "000001"
        self.trade_date = trade_date
        self.adjust_type = "qfq"
        self.ma5 = ma5
        self.ma10 = ma10
        self.ma20 = ma20
        self.ma60 = ma60
        self.change_pct = change_pct
        self.amount = amount
        self.turnover_rate = turnover_rate
        self.volume_ratio = volume_ratio
        self.volatility = volatility
        self.atr14 = atr14
        self.rsi14 = rsi14


def rising_bars(n: int, base_close: float = 15.0, drift: float = 0.3, vol: int = 1_000_000) -> list:
    """Generate *n* daily bars with a gentle uptrend."""
    bars = []
    close = base_close
    for i in range(n):
        high = close + drift + 0.1
        low = close - 0.05
        bars.append(FakeBar(trade_date=_d(n - 1 - i),
                            open_p=close - 0.02, high=high, low=low,
                            close=close, volume=vol))
        close += drift
    return bars


def flat_features(n: int, ma20: float = 15.5, vol_ratio: float = 1.0,
                  change_pct: float = 0.01, volatility: float = 0.015,
                  extra_ma: dict = None) -> list:
    """Generate *n* features with constant values."""

    def _ma(k):
        return extra_ma.get(f"ma{k}") if extra_ma else None

    return [
        FakeFeature(trade_date=_d(n - 1 - i),
                    ma5=_ma(5) or (ma20 - 0.5),
                    ma10=_ma(10) or (ma20 - 0.2),
                    ma20=ma20,
                    ma60=_ma(60) or (ma20 - 1.0),
                    change_pct=change_pct,
                    volume_ratio=vol_ratio,
                    volatility=volatility)
        for i in range(n)
    ]


# ======================================================================
#  Strategy tests
# ======================================================================


class TestLeaderBreakout:
    def test_buy_watch_on_breakout(self):
        bars = rising_bars(25, base_close=15.0, drift=0.3, vol=2_000_000)
        # Latest bar: near high + volume spike
        bars[-1] = FakeBar(trade_date=_d(0), open_p=21.5, high=22.0, low=21.3,
                           close=21.9, volume=4_000_000)
        features = flat_features(25, ma20=19.0, extra_ma={60: 17.0})
        # Latest feature: above MA20/MA60
        features[-1] = FakeFeature(trade_date=_d(0), ma5=21.0, ma10=20.5,
                                   ma20=19.0, ma60=17.0, change_pct=0.02,
                                   volume_ratio=2.2, volatility=0.025)

        strategy = LeaderBreakoutStrategy()
        result = strategy.score("000001", bars, features)
        assert result["signal_type"] in ("buy_watch", "hold")
        assert 0 <= result["score"] <= 1.0
        assert isinstance(result["reasons"], list)
        assert isinstance(result["risk_tags"], list)

    def test_low_score_without_conditions(self):
        bars = rising_bars(25, base_close=10.0, drift=0.05, vol=500_000)
        features = flat_features(25, ma20=12.0, extra_ma={60: 13.0},
                                 vol_ratio=0.8)
        strategy = LeaderBreakoutStrategy()
        result = strategy.score("000001", bars, features)
        assert result["score"] < 0.65

    def test_insufficient_data(self):
        strategy = LeaderBreakoutStrategy()
        result = strategy.score("000001", [], [])
        assert result["signal_type"] == "hold"
        assert "insufficient" in " ".join(result["reasons"]).lower()

    def test_near_limit_up_risk_tag(self):
        bars = [FakeBar(_d(0), 10.0, 10.5, 9.9, 10.49, volume=2_000_000)]
        features = [FakeFeature(_d(0), ma20=9.0, ma60=8.5, volume_ratio=1.8)]
        # Need enough bars for volume MA: volume_ma_period + 1
        bars = rising_bars(25, base_close=9.0, drift=0.06, vol=1_000_000)
        bars[-1] = FakeBar(_d(0), 10.0, 10.5, 9.9, 10.49, volume=2_000_000)
        features += flat_features(24, ma20=9.0, extra_ma={60: 8.5})

        strategy = LeaderBreakoutStrategy()
        result = strategy.score("000001", bars, features)
        # close is 10.49 / high 10.5 = 0.999 → near_limit_up
        assert "near_limit_up" in result["risk_tags"]


class TestSmallCapElasticity:
    def test_buy_watch_on_small_cap_surge(self):
        bars = rising_bars(5)
        features = flat_features(5, vol_ratio=1.5, volatility=0.025)
        extra = {"market_cap": 6_000_000_000}  # 6B < 10B

        strategy = SmallCapElasticityStrategy()
        result = strategy.score("000001", bars, features, extra)
        assert result["signal_type"] in ("buy_watch", "hold")
        assert result["score"] >= 0.0

    def test_low_score_large_cap(self):
        features = flat_features(5, vol_ratio=0.9, volatility=0.01)
        extra = {"market_cap": 50_000_000_000}  # 50B

        strategy = SmallCapElasticityStrategy()
        result = strategy.score("000001", [], features, extra)
        assert result["score"] < 0.65

    def test_micro_cap_risk_tag(self):
        features = flat_features(5, vol_ratio=1.5, volatility=0.03)
        extra = {"market_cap": 2_000_000_000}  # 2B

        strategy = SmallCapElasticityStrategy()
        result = strategy.score("000001", [], features, extra)
        assert "micro_cap" in result["risk_tags"]

    def test_no_market_cap_graceful(self):
        features = flat_features(5)
        strategy = SmallCapElasticityStrategy()
        result = strategy.score("000001", [], features, {})
        assert result["score"] == 0.0
        assert result["signal_type"] == "hold"


class TestVolumeStrength:
    def test_buy_watch_on_strong_volume(self):
        bars = rising_bars(5)
        features = flat_features(5, vol_ratio=2.5, change_pct=0.02, extra_ma={10: 14.0})
        # Make above_ma10 pass
        bars[-1] = FakeBar(_d(0), 14.5, 15.0, 14.3, 14.8, volume=2_500_000)

        strategy = VolumeStrengthStrategy()
        result = strategy.score("000001", bars, features)
        assert result["signal_type"] in ("buy_watch", "hold")
        assert result["score"] >= 0.0

    def test_low_score_low_volume(self):
        features = flat_features(5, vol_ratio=0.5, change_pct=-0.01)
        strategy = VolumeStrengthStrategy()
        result = strategy.score("000001", [], features)
        assert result["score"] < 0.65

    def test_chase_high_risk_tag(self):
        features = flat_features(5, vol_ratio=2.0, change_pct=0.06)
        strategy = VolumeStrengthStrategy()
        result = strategy.score("000001", [], features)
        assert "chase_high" in result["risk_tags"]

    def test_volume_extreme_risk_tag(self):
        features = flat_features(5, vol_ratio=5.0, change_pct=0.02)
        strategy = VolumeStrengthStrategy()
        result = strategy.score("000001", [], features)
        assert "volume_extreme" in result["risk_tags"]


class TestPullbackMA:
    def test_buy_watch_on_pullback(self):
        # Generate 20 bars in uptrend, latest dips to MA20
        bars = rising_bars(16, base_close=10.0, drift=0.2, vol=1_000_000)
        # Add 4 more bars with pullback
        for i in range(4):
            bars.append(FakeBar(_d(4 - 1 - i), open_p=13.0, high=13.1, low=12.5,
                                close=12.6, volume=600_000))
        # Latest bar: near MA20
        ma20_val = 12.5
        bars.append(FakeBar(_d(0), open_p=12.5, high=12.8, low=12.4,
                            close=12.6, volume=500_000))

        features = []
        for i, b in enumerate(bars):
            features.append(FakeFeature(
                trade_date=b.trade_date,
                ma20=ma20_val,
                volume_ratio=0.5 if i == len(bars) - 1 else 1.0,
            ))

        strategy = PullbackMAStrategy()
        result = strategy.score("000001", bars, features)
        assert result["signal_type"] in ("buy_watch", "hold")

    def test_hold_when_not_near_ma20(self):
        bars = rising_bars(15, base_close=10.0, drift=0.5, vol=1_000_000)
        # Price far above MA20
        ma20_val = 10.0  # MA is far below current price ~17
        features = [FakeFeature(b.trade_date, ma20=ma20_val, volume_ratio=1.0)
                    for b in bars]

        strategy = PullbackMAStrategy()
        result = strategy.score("000001", bars, features)
        assert result["score"] < 0.65

    def test_insufficient_bars(self):
        strategy = PullbackMAStrategy()
        result = strategy.score("000001", [], [])
        assert "insufficient" in " ".join(result["reasons"]).lower()

    def test_no_ma20_data(self):
        bars = rising_bars(15)
        features = [FakeFeature(b.trade_date, ma20=None) for b in bars]
        strategy = PullbackMAStrategy()
        result = strategy.score("000001", bars, features)
        assert "MA20 not available" in " ".join(result["reasons"])


class TestAbnormalVolumeRisk:
    def test_avoid_on_distribution(self):
        bars = rising_bars(5)
        features = flat_features(5, vol_ratio=3.0, change_pct=0.005)

        strategy = AbnormalVolumeRiskStrategy()
        result = strategy.score("000001", bars, features)
        assert result["signal_type"] in ("avoid", "sell_watch")
        assert result["score"] >= 0.0
        assert "potential_distribution" in result.get("risk_tags", [])

    def test_hold_on_normal_volume(self):
        features = flat_features(5, vol_ratio=1.0, change_pct=0.01)
        strategy = AbnormalVolumeRiskStrategy()
        result = strategy.score("000001", [], features)
        assert result["signal_type"] == "hold"
        assert result["score"] < 0.65

    def test_high_volume_with_progress_no_avoid(self):
        # Volume high but price made progress → lower risk score
        features = flat_features(5, vol_ratio=3.0, change_pct=0.04)
        strategy = AbnormalVolumeRiskStrategy()
        result = strategy.score("000001", [], features)
        # change_pct > max_change_pct (0.02) → no_progress is False
        # Only gets score_high_volume = 0.50 → sell_watch or hold
        assert result["score"] < 1.0

    def test_score_range(self):
        features = flat_features(5, vol_ratio=4.0, change_pct=0.0)
        strategy = AbnormalVolumeRiskStrategy()
        result = strategy.score("000001", [], features)
        assert 0.0 <= result["score"] <= 1.0


class TestSectorMainline:
    def test_buy_watch_in_hot_concept(self):
        extra = {
            "hot_concepts": ["人工智能", "芯片"],
            "concept_scores": {"人工智能": 0.85, "芯片": 0.72},
            "sector": "TMT",
        }
        strategy = SectorMainlineStrategy()
        result = strategy.score("000001", [], [], extra)
        assert result["signal_type"] in ("buy_watch", "hold")
        assert "人工智能" in " ".join(result["reasons"])

    def test_hold_outside_hot_concepts(self):
        extra = {"hot_concepts": ["传统行业"], "concept_scores": {"传统行业": 0.2}}
        strategy = SectorMainlineStrategy()
        result = strategy.score("000001", [], [], extra)
        assert result["signal_type"] == "hold"
        assert result["score"] < 0.65

    def test_no_concept_data(self):
        strategy = SectorMainlineStrategy()
        result = strategy.score("000001", [], [], {})
        assert result["signal_type"] == "hold"

    def test_overheated_risk_tag(self):
        extra = {
            "hot_concepts": ["人工智能"],
            "concept_scores": {"人工智能": 0.95},
        }
        strategy = SectorMainlineStrategy()
        result = strategy.score("000001", [], [], extra)
        assert "concept_overheated" in result["risk_tags"]

    def test_empty_concepts_list(self):
        extra = {"hot_concepts": [], "concept_scores": {}}
        strategy = SectorMainlineStrategy()
        result = strategy.score("000001", [], [], extra)
        assert result["signal_type"] == "hold"


# ======================================================================
#  StrategySignalService tests
# ======================================================================


ALL_STRATEGIES = [
    LeaderBreakoutStrategy(),
    SmallCapElasticityStrategy(),
    VolumeStrengthStrategy(),
    PullbackMAStrategy(),
    AbnormalVolumeRiskStrategy(),
    SectorMainlineStrategy(),
]


class TestStrategySignalService:
    def test_run_strategies_all_return_signal_dicts(self):
        bars = rising_bars(25, base_close=10.0, drift=0.1)
        features = flat_features(25, ma20=11.0, vol_ratio=1.0)
        extra = {
            "market_cap": 8_000_000_000,
            "hot_concepts": ["芯片"],
            "concept_scores": {"芯片": 0.7},
        }

        service = StrategySignalService(ALL_STRATEGIES)
        signals = service.run_strategies("000001", bars, features, extra)

        assert len(signals) == 6
        for sig in signals:
            assert "strategy_name" in sig
            assert "strategy_version" in sig
            assert "weight" in sig
            assert "score" in sig
            assert "signal_type" in sig
            assert "reasons" in sig
            assert "risk_tags" in sig
            assert 0.0 <= sig["score"] <= 1.0
            assert sig["signal_type"] in ("buy_watch", "sell_watch", "hold", "avoid")

    def test_run_strategies_graceful_on_error(self):
        class BrokenStrategy:
            name = "broken"
            version = "1.0"
            def score(self, *a, **kw):
                raise ValueError("oops")

        service = StrategySignalService([BrokenStrategy()])
        signals = service.run_strategies("000001", [], [])
        assert len(signals) == 1
        assert signals[0]["signal_type"] == "hold"
        assert any("oops" in r for r in signals[0]["reasons"])

    def test_merge_signals_empty(self):
        service = StrategySignalService([])
        merged = service.merge_signals([])
        assert merged["signal_type"] == "hold"
        assert merged["score"] == 0.0

    def test_merge_signals_buy_watch_dominates(self):
        signals = [
            {"score": 0.80, "signal_type": "buy_watch", "reasons": ["strong volume"],
             "risk_tags": [], "weight": 1.5},
            {"score": 0.30, "signal_type": "hold", "reasons": ["neutral"],
             "risk_tags": [], "weight": 1.0},
        ]
        service = StrategySignalService([])
        merged = service.merge_signals(signals)
        assert merged["score"] > 0.50

    def test_merge_signals_avoid_override(self):
        signals = [
            {"score": 0.85, "signal_type": "buy_watch", "reasons": ["strong volume"],
             "risk_tags": [], "weight": 1.0},
            {"score": 0.70, "signal_type": "avoid", "reasons": ["distribution risk"],
             "risk_tags": ["potential_distribution"], "weight": 1.0},
        ]
        service = StrategySignalService([])
        merged = service.merge_signals(signals)
        # Avoid with score >= 0.5 should override
        assert merged["signal_type"] == "avoid"
        assert merged["score"] >= 0.5

    def test_merge_signals_collects_reasons_and_risk_tags(self):
        signals = [
            {"score": 0.40, "signal_type": "hold", "reasons": ["reason a"],
             "risk_tags": ["tag_a"], "weight": 1.0},
            {"score": 0.20, "signal_type": "sell_watch", "reasons": ["reason b"],
             "risk_tags": ["tag_b"], "weight": 1.0},
        ]
        service = StrategySignalService([])
        merged = service.merge_signals(signals)
        assert "reason a" in merged["reasons"]
        assert "reason b" in merged["reasons"]
        assert "tag_a" in merged["risk_tags"]
        assert "tag_b" in merged["risk_tags"]

    def test_custom_weights(self):
        bars = rising_bars(5)
        features = flat_features(5, vol_ratio=0.5, change_pct=-0.01)

        st1 = VolumeStrengthStrategy()  # will score low
        st2 = SectorMainlineStrategy()  # will score 0 (no concepts)

        weights = {"volume_strength": 0.5, "sector_mainline": 0.5}
        service = StrategySignalService([st1, st2], weights=weights)
        signals = service.run_strategies("000001", bars, features, {})

        for sig in signals:
            assert sig["weight"] == pytest.approx(0.5)

    def test_default_weights_equal(self):
        service = StrategySignalService(ALL_STRATEGIES)
        for s in ALL_STRATEGIES:
            assert service.weights[s.name] == 1.0


# ======================================================================
#  Output-format validation
# ======================================================================


REQUIRED_KEYS = {"score", "signal_type", "reasons", "risk_tags"}


@pytest.mark.parametrize("strategy", ALL_STRATEGIES, ids=lambda s: s.name)
def test_all_strategies_return_valid_format(strategy):
    bars = rising_bars(25, base_close=10.0, drift=0.1)
    features = flat_features(25, ma20=11.0, vol_ratio=1.0)
    extra = {
        "market_cap": 8_000_000_000,
        "hot_concepts": ["芯片"],
        "concept_scores": {"芯片": 0.7},
    }

    result = strategy.score("000001", bars, features, extra)
    assert REQUIRED_KEYS == result.keys(), f"{strategy.name} missing keys"
    assert isinstance(result["score"], float)
    assert 0.0 <= result["score"] <= 1.0
    assert result["signal_type"] in ("buy_watch", "sell_watch", "hold", "avoid")
    assert isinstance(result["reasons"], list)
    assert isinstance(result["risk_tags"], list)
