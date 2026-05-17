import { useEffect, useState, useCallback } from 'react';
import { api, StrategyInfo, formatTime } from '../lib/api';

export default function StrategyPage() {
  const [strategies, setStrategies] = useState<StrategyInfo[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await api.getStrategies();
    if (res.success) {
      setStrategies(res.data);
    } else {
      setError(res.error || '获取策略列表失败');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner" />
        <span>加载中...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <div className="error-banner">
          <div>{error}</div>
          <button className="btn retry-btn" onClick={fetchData}>
            重试
          </button>
        </div>
      </div>
    );
  }

  const empty = !strategies || strategies.length === 0;

  return (
    <div>
      <div className="page-header">
        <h2>策略库</h2>
        <span style={{ fontSize: 13, color: '#999' }}>
          共 {strategies?.length ?? 0} 个策略
        </span>
      </div>

      {empty && (
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>暂无策略数据</div>
        </div>
      )}

      {!empty && (
        <div className="strategy-grid">
          {strategies!.map((s) => (
            <div
              key={s.id}
              className="strategy-card"
              onClick={() =>
                setExpandedId(expandedId === s.id ? null : s.id)
              }
            >
              <div className="strategy-name">{s.name}</div>
              <div className="strategy-status">
                <span
                  className={`badge ${
                    s.status === 'active'
                      ? 'badge-green'
                      : s.status === 'watch'
                        ? 'badge-orange'
                        : s.status === 'suspended'
                          ? 'badge-failed'
                          : 'badge-disabled'
                  }`}
                >
                  {s.status === 'active'
                    ? '活跃'
                    : s.status === 'watch'
                      ? '观察'
                      : s.status === 'suspended'
                        ? '暂停'
                        : s.status === 'retired'
                          ? '已归档'
                          : s.status || '未知'}
                </span>
                <span style={{ marginLeft: 8, fontSize: 12, color: '#999' }}>
                  v{s.version}
                </span>
              </div>
              <div className="strategy-desc">{s.description}</div>
              <div className="strategy-meta">
                更新于 {formatTime(s.updated_at)}
              </div>

              {expandedId === s.id && s.signals && s.signals.length > 0 && (
                <div
                  style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid #f0f0f0' }}
                >
                  <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 8 }}>
                    最近信号
                  </div>
                  <table>
                    <thead>
                      <tr>
                        <th>代码</th>
                        <th>名称</th>
                        <th>动作</th>
                        <th>置信度</th>
                      </tr>
                    </thead>
                    <tbody>
                      {s.signals.map((sig, i) => (
                        <tr key={i}>
                          <td>{sig.stock_code}</td>
                          <td>{sig.stock_name}</td>
                          <td>{sig.action}</td>
                          <td>
                            <span
                              className={`badge ${
                                sig.confidence >= 0.7
                                  ? 'badge-green'
                                  : sig.confidence >= 0.4
                                    ? 'badge-orange'
                                    : 'badge-disabled'
                              }`}
                            >
                              {(sig.confidence * 100).toFixed(0)}%
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {expandedId === s.id && (!s.signals || s.signals.length === 0) && (
                <div
                  style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid #f0f0f0', color: '#999', fontSize: 13 }}
                >
                  暂无信号数据
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
