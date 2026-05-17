import { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { api, StockAnalysis } from '../lib/api';

export default function StockAnalysisPage() {
  const { code: urlCode } = useParams<{ code?: string }>();
  const navigate = useNavigate();

  const [searchCode, setSearchCode] = useState(urlCode || '');
  const [analysis, setAnalysis] = useState<StockAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const doSearch = useCallback(
    async (code: string) => {
      const trimmed = code.trim();
      if (!trimmed) return;
      setLoading(true);
      setError(null);
      setAnalysis(null);
      navigate(`/stock/${trimmed}`, { replace: true });
      const res = await api.getStockAnalysis(trimmed);
      if (res.success) {
        setAnalysis(res.data);
      } else {
        setError(res.error || '获取分析数据失败');
      }
      setLoading(false);
    },
    [navigate],
  );

  useEffect(() => {
    if (urlCode) {
      setSearchCode(urlCode);
      doSearch(urlCode);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    doSearch(searchCode);
  };

  const indKeys = analysis?.technical_indicators
    ? Object.keys(analysis.technical_indicators)
    : [];

  return (
    <div>
      <div className="page-header">
        <h2>个股分析</h2>
      </div>

      <form className="search-bar" onSubmit={handleSubmit}>
        <input
          type="text"
          placeholder="输入股票代码，如 600000"
          value={searchCode}
          onChange={(e) => setSearchCode(e.target.value)}
        />
        <button className="btn btn-primary" type="submit" disabled={loading}>
          {loading ? '查询中...' : '查询'}
        </button>
      </form>

      {error && (
        <div className="error-banner">
          <div>{error}</div>
        </div>
      )}

      {loading && (
        <div className="loading-container">
          <div className="spinner" />
          <span>正在获取分析数据...</span>
        </div>
      )}

      {!loading && !error && !analysis && (
        <div
          className="empty-state"
          style={{ padding: '60px 24px' }}
        >
          <div className="empty-icon">--</div>
          <div>输入股票代码开始分析</div>
          <div style={{ fontSize: 13, marginTop: 8, color: '#999' }}>
            支持 6 位数字代码，如 600000（浦发银行）
          </div>
        </div>
      )}

      {!loading && analysis && (
        <div>
          {/* Basic info */}
          <div className="card">
            <div className="card-title">
              {analysis.stock_code} {analysis.stock_name}
            </div>
            {analysis.basic_info && Object.keys(analysis.basic_info).length > 0 && (
              <div style={{ fontSize: 14, lineHeight: 1.8 }}>
                {Object.entries(analysis.basic_info).map(([k, v]) => (
                  <div key={k} className="account-detail">
                    <span className="label">{k}</span>
                    <span className="value">{String(v)}</span>
                  </div>
                ))}
              </div>
            )}
            {(!analysis.basic_info || Object.keys(analysis.basic_info).length === 0) && (
              <div style={{ color: '#999', fontSize: 13 }}>
                暂无基础信息
              </div>
            )}
          </div>

          {/* Technical indicators */}
          <div className="analysis-section">
            <h3>技术指标</h3>
            {indKeys.length > 0 ? (
              <div className="indicator-grid">
                {indKeys.map((key) => {
                  const val = analysis.technical_indicators![key];
                  return (
                    <div key={key} className="indicator-item">
                      <div className="indicator-value">
                        {typeof val === 'number'
                          ? val.toFixed(2)
                          : String(val)}
                      </div>
                      <div className="indicator-label">{key}</div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div style={{ color: '#999', fontSize: 13, padding: 12 }}>
                暂无技术指标数据
              </div>
            )}
          </div>

          {/* Signals */}
          <div className="analysis-section">
            <h3>策略信号</h3>
            {analysis.signals && analysis.signals.length > 0 ? (
              <div className="card" style={{ padding: 0 }}>
                <div className="table-wrapper">
                  <table>
                    <thead>
                      <tr>
                        <th>动作</th>
                        <th>置信度</th>
                        <th>理由</th>
                      </tr>
                    </thead>
                    <tbody>
                      {analysis.signals.map((sig, i) => (
                        <tr key={i}>
                          <td>
                            <span
                              className={`badge ${
                                sig.action === 'BUY_WATCH'
                                  ? 'badge-green'
                                  : sig.action === 'SELL_WATCH'
                                    ? 'badge-failed'
                                    : sig.action === 'HOLD'
                                      ? 'badge-blue'
                                      : 'badge-orange'
                              }`}
                            >
                              {sig.action}
                            </span>
                          </td>
                          <td>
                            {sig.confidence != null
                              ? `${(sig.confidence * 100).toFixed(0)}%`
                              : '—'}
                          </td>
                          <td style={{ fontSize: 13 }}>{sig.reason || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <div style={{ color: '#999', fontSize: 13, padding: 12 }}>
                暂无策略信号
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
