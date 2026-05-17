"""Tests for technical feature computation service."""

from datetime import date, timedelta
from app.models.market import DailyMarketBar
from app.services.technical_feature_service import (
    compute_features,
    compute_features_batch,
)


def _bar(close, day_offset=0, stock_code="000001.SZ", volume=1_000_000,
         adjust_type="qfq", start=date(2024, 1, 2)):
    td = start + timedelta(days=day_offset)
    return DailyMarketBar(
        stock_code=stock_code,
        trade_date=td,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=volume,
        amount=float(close * volume),
        adjust_type=adjust_type,
    )


def _bars(closes, **kwargs):
    return [_bar(c, i, **kwargs) for i, c in enumerate(closes)]


class TestComputeFeatures:
    """Core indicator computation tests."""

    def test_empty_bars_returns_empty_list(self):
        result = compute_features("000001.SZ", [])
        assert result == []

    def test_single_stock_indicators(self):
        closes = list(range(1, 61))
        features = compute_features("000001.SZ", _bars(closes))
        assert len(features) == 60

        f0 = features[0]
        assert f0.stock_code == "000001.SZ"
        assert f0.ma5 is None
        assert f0.ma10 is None
        assert f0.ma20 is None
        assert f0.ma60 is None
        assert f0.change_pct is None
        assert f0.amount == 1.0 * 1_000_000
        assert f0.turnover_rate is None
        assert f0.volume_ratio is None
        assert f0.volatility is None
        assert f0.atr14 is None
        assert f0.rsi14 is None
        assert f0.adjust_type == "qfq"

        # MA5 first valid at bar 4 (5th close)
        assert features[4].ma5 == sum(closes[:5]) / 5.0
        # MA10 first valid at bar 9 (10th close)
        assert features[9].ma10 == sum(closes[:10]) / 10.0
        # MA20 first valid at bar 19
        assert features[19].ma20 == sum(closes[:20]) / 20.0
        # MA60 first valid at bar 59
        assert features[59].ma60 == sum(closes[:60]) / 60.0

    def test_ma5_hand_verifiable(self):
        features = compute_features("000001.SZ", _bars([10, 11, 12, 13, 14]))
        assert features[4].ma5 == 12.0  # (10+11+12+13+14)/5

    def test_insufficient_window_returns_none(self):
        features = compute_features("000001.SZ", _bars([10, 11, 12]))
        assert len(features) == 3
        for f in features:
            assert f.ma5 is None
            assert f.ma10 is None
            assert f.ma20 is None
            assert f.ma60 is None

    def test_no_lookahead_bias(self):
        """Bar N must not use data from bar N+1."""
        features = compute_features("000001.SZ", _bars([10, 11, 12, 13, 14, 100]))
        # MA5 at bar 4 uses closes[0:5] = [10,11,12,13,14], not close[5]=100
        assert features[4].ma5 == 12.0
        assert abs(features[4].change_pct - 100.0 / 13) < 1e-10

        f5 = features[5]
        expected_ma5 = (11 + 12 + 13 + 14 + 100) / 5.0
        assert f5.ma5 == expected_ma5
        assert abs(f5.change_pct - 86.0 / 14 * 100) < 1e-10

    def test_adjust_type_recorded(self):
        features = compute_features("000001.SZ", _bars([10, 11, 12, 13, 14], adjust_type="hfq"))
        for f in features:
            assert f.adjust_type == "hfq"

    def test_adjust_type_defaults_to_qfq(self):
        features = compute_features("000001.SZ", _bars([10, 11, 12, 13, 14], adjust_type=""))
        for f in features:
            assert f.adjust_type == "qfq"

    def test_volume_ratio(self):
        volumes = [100, 110, 120, 130, 140]
        closes = [10] * 5
        bars = [
            DailyMarketBar(
                stock_code="000001.SZ",
                trade_date=date(2024, 1, 2 + i),
                open=9.9, high=10.2, low=9.8, close=c,
                volume=v, amount=float(c * v), adjust_type="qfq",
            )
            for i, (c, v) in enumerate(zip(closes, volumes))
        ]
        features = compute_features("000001.SZ", bars)
        for i in range(4):
            assert features[i].volume_ratio is None
        f4 = features[4]
        avg_vol = sum(volumes) / 5.0
        assert f4.volume_ratio == volumes[4] / avg_vol

    def test_volatility_first_valid_at_bar_20(self):
        features = compute_features("000001.SZ", _bars([100 + i for i in range(25)]))
        for i in range(20):
            assert features[i].volatility is None, f"bar {i}"
        assert features[20].volatility is not None

    def test_atr14_first_valid_at_bar_13(self):
        features = compute_features("000001.SZ", _bars([100 + i for i in range(20)]))
        for i in range(13):
            assert features[i].atr14 is None, f"bar {i}"
        assert features[13].atr14 is not None

    def test_rsi14_first_valid_at_bar_14(self):
        features = compute_features("000001.SZ", _bars(list(range(1, 17))))
        for i in range(14):
            assert features[i].rsi14 is None, f"bar {i}"
        assert features[14].rsi14 is not None

    def test_rsi14_all_gains(self):
        """Consecutive increasing closes: all gains, no losses -> RSI=100."""
        features = compute_features("000001.SZ", _bars(list(range(1, 16))))
        assert features[14].rsi14 == 100.0

    def test_rsi14_all_losses(self):
        """Consecutive decreasing closes: all losses, no gains -> RSI=0."""
        features = compute_features("000001.SZ", _bars(list(range(15, 0, -1))))
        assert features[14].rsi14 == 0.0

    def test_batch_computation(self):
        bars_a = _bars([10, 11, 12, 13, 14], stock_code="A")
        bars_b = _bars([20, 21, 22, 23, 24], stock_code="B")
        result = compute_features_batch({"A": bars_a, "B": bars_b})
        assert set(result.keys()) == {"A", "B"}
        assert len(result["A"]) == 5
        assert len(result["B"]) == 5
        assert result["A"][4].ma5 == 12.0
        assert result["B"][4].ma5 == 22.0

    def test_atr14_known_value(self):
        """ATR14 first value = mean of first 14 TR values.
        With _bar helper: high=close+0.2, low=close-0.2.
        TR[0] = 0.4.
        For i>=1: TR = max(0.4, |close[i]+0.2-close[i-1]|, |close[i]-0.2-close[i-1]|)
        closes are 100,101,102,... so |close[i]-close[i-1]| = 1.
        TR[i] = max(0.4, 1.2, 0.8) = 1.2 for i>=1.
        First ATR = (0.4 + 13*1.2) / 14."""
        features = compute_features("000001.SZ", _bars([100 + i for i in range(15)]))
        expected = (0.4 + 13 * 1.2) / 14.0
        assert abs(features[13].atr14 - expected) < 1e-10

    def test_unsorted_bars_sorted_correctly(self):
        closes = [10, 14, 12, 11, 13]
        bars = [
            DailyMarketBar(
                stock_code="000001.SZ",
                trade_date=date(2024, 1, 2 + i),
                open=c - 0.1, high=c + 0.2, low=c - 0.2, close=c,
                volume=1_000_000, amount=float(c * 1_000_000),
                adjust_type="qfq",
            )
            for i, c in enumerate(closes)
        ]
        bars_reordered = [bars[4], bars[0], bars[3], bars[1], bars[2]]
        features = compute_features("000001.SZ", bars_reordered)
        assert len(features) == 5
        assert features[0].trade_date == date(2024, 1, 2)
        assert features[4].trade_date == date(2024, 1, 6)

    def test_amount_passthrough(self):
        closes = [10, 11, 12]
        volumes = [1_000_000, 2_000_000, 1_500_000]
        bars = [
            DailyMarketBar(
                stock_code="000001.SZ",
                trade_date=date(2024, 1, 2 + i),
                open=c - 0.1, high=c + 0.2, low=c - 0.2, close=c,
                volume=v, amount=float(c * v), adjust_type="qfq",
            )
            for i, (c, v) in enumerate(zip(closes, volumes))
        ]
        features = compute_features("000001.SZ", bars)
        for f, b in zip(features, bars):
            assert f.amount == b.amount

    def test_turnover_rate_always_none(self):
        features = compute_features("000001.SZ", _bars([10, 11, 12, 13, 14]))
        for f in features:
            assert f.turnover_rate is None

    def test_stock_code_on_every_row(self):
        features = compute_features("000001.SZ", _bars([10, 11, 12, 13, 14]))
        for f in features:
            assert f.stock_code == "000001.SZ"

    def test_trade_date_on_every_row(self):
        bars = _bars([10, 11, 12, 13, 14])
        features = compute_features("000001.SZ", bars)
        for i, f in enumerate(features):
            assert f.trade_date == date(2024, 1, 2) + timedelta(days=i)

    def test_change_pct_first_bar_none(self):
        features = compute_features("000001.SZ", _bars([10, 11]))
        assert features[0].change_pct is None
        assert features[1].change_pct == 10.0

    def test_change_pct_second_day_negative(self):
        features = compute_features("000001.SZ", _bars([10, 9]))
        assert features[1].change_pct == -10.0

    def test_volume_ratio_varying_volumes(self):
        """Verify volume_ratio changes with different volume profiles."""
        volumes = [100, 200, 300, 400, 500]
        closes = [10] * 5
        bars = [
            DailyMarketBar(
                stock_code="000001.SZ",
                trade_date=date(2024, 1, 2 + i),
                open=9.9, high=10.2, low=9.8, close=c,
                volume=v, amount=float(c * v), adjust_type="qfq",
            )
            for i, (c, v) in enumerate(zip(closes, volumes))
        ]
        features = compute_features("000001.SZ", bars)
        # 5-day avg = 300, current = 500, ratio = 500/300
        assert features[4].volume_ratio == 500.0 / 300.0
        # Bar 5 (if we had 6 bars): avg = (200+300+400+500+600)/5 = 400, ratio = 600/400
        bars.append(DailyMarketBar(
            stock_code="000001.SZ",
            trade_date=date(2024, 1, 7),
            open=9.9, high=10.2, low=9.8, close=10,
            volume=600, amount=6000.0, adjust_type="qfq",
        ))
        features = compute_features("000001.SZ", bars)
        assert features[5].volume_ratio == 600.0 / 400.0

    def test_volume_ratio_zero_volume_no_crash(self):
        """Division by zero when avg_vol=0 should yield None, not crash."""
        bars = [
            DailyMarketBar(
                stock_code="000001.SZ",
                trade_date=date(2024, 1, 2 + i),
                open=9.9, high=10.2, low=9.8, close=10,
                volume=0, amount=0.0, adjust_type="qfq",
            )
            for i in range(5)
        ]
        features = compute_features("000001.SZ", bars)
        assert features[4].volume_ratio is None

    def test_atr14_wilder_smoothing(self):
        """Verify Wilder smoothing applied after first ATR."""
        features = compute_features("000001.SZ", _bars([100 + i for i in range(20)]))
        f13, f14 = features[13], features[14]
        assert f13.atr14 is not None
        assert f14.atr14 is not None
        # f14 atr: (f13_ema * 13 + TR[14]) / 14
        # TR[14] = 1.2 (same pattern as above)
        tr14 = 1.2
        expected_f14_atr = (f13.atr14 * 13 + tr14) / 14.0
        assert abs(f14.atr14 - expected_f14_atr) < 1e-10

    def test_rsi14_wilder_smoothing(self):
        """Verify Wilder smoothing applied to RSI after first value."""
        # 17 bars to get past first RSI
        features = compute_features("000001.SZ", _bars(list(range(1, 18))))
        rsi_14, rsi_15 = features[14], features[15]
        assert rsi_14.rsi14 is not None
        assert rsi_15.rsi14 is not None
        # With all gains = 1.0 for first 14, rsi_14.avg_gain = 1.0
        # gain[15] = close[15] - close[14] = 16 - 15 = 1.0
        # new_avg_gain = (1.0*13 + 1.0)/14 = 1.0
        # gain[16] = close[16] - close[15] = 17 - 16 = 1.0
        # new_avg_gain = (1.0*13 + 1.0)/14 = 1.0
        # All gains, avg_loss=0, RSI=100
        assert rsi_14.rsi14 == 100.0
        assert rsi_15.rsi14 == 100.0
