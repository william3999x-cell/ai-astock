import { useEffect, useState, useCallback, useMemo } from 'react';
import { api, WatchlistItem } from '../lib/api';

const STATUS_FILTERS = [
  { key: '', label: '全部' },
  { key: 'active', label: '活跃' },
  { key: 'ai_selected', label: 'AI 选中' },
  { key: 'holding', label: '持仓' },
  { key: 'expired', label: '已过期' },
];

export default function WatchlistPage() {
  const [items, setItems] = useState<WatchlistItem[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [sortAsc, setSortAsc] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = statusFilter ? `status=${statusFilter}` : undefined;
    const res = await api.getWatchlist(params);
    if (res.success) {
      setItems(res.data);
    } else {
      setError(res.error || '获取观察池失败');
    }
    setLoading(false);
  }, [statusFilter]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleRefresh = async () => {
    setRefreshing(true);
    await fetchData();
    setRefreshing(false);
  };

  const sorted = useMemo(() => {
    if (!items) return [];
    return [...items].sort((a, b) => {
      const sa = a.ai_priority_score ?? a.score ?? 0;
      const sb = b.ai_priority_score ?? b.score ?? 0;
      return sortAsc ? sa - sb : sb - sa;
    });
  }, [items, sortAsc]);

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

  const empty = !items || items.length === 0;

  return (
    <div>
      <div className="page-header">
        <h2>观察池</h2>
        <button className="btn" disabled={refreshing} onClick={handleRefresh}>
          {refreshing ? '刷新中...' : '刷新'}
        </button>
      </div>

      <div className="filter-bar">
        <span className="filter-label">按状态：</span>
        {STATUS_FILTERS.map((f) => (
          <button
            key={f.key}
            className={`status-tab${statusFilter === f.key ? ' active' : ''}`}
            onClick={() => setStatusFilter(f.key)}
          >
            {f.label}
          </button>
        ))}
      </div>

      {empty && (
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>
            {statusFilter ? `暂无「${STATUS_FILTERS.find((f) => f.key === statusFilter)?.label}」状态的股票` : '观察池为空'}
          </div>
          <div style={{ fontSize: 13, marginTop: 8 }}>
            全市场扫描后符合条件的股票会自动加入
          </div>
        </div>
      )}

      {!empty && (
        <div className="card">
          <div className="card-title">
            当前观察
            <span style={{ fontWeight: 400, fontSize: 13, color: '#999', marginLeft: 8 }}>
              （{items!.length} 只）
            </span>
          </div>
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>代码</th>
                  <th>名称</th>
                  <th>来源</th>
                  <th>评分</th>
                  <th>
                    <button
                      className="btn"
                      style={{ padding: 0, border: 'none', background: 'none', fontWeight: 600, fontSize: 13, cursor: 'pointer' }}
                      onClick={() => setSortAsc(!sortAsc)}
                    >
                      AI 优先级 {sortAsc ? '↑' : '↓'}
                    </button>
                  </th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((item) => (
                  <tr key={item.stock_code}>
                    <td style={{ fontFamily: 'monospace' }}>{item.stock_code}</td>
                    <td style={{ fontWeight: 600 }}>{item.stock_name}</td>
                    <td>{item.source_type}</td>
                    <td>{item.score ?? '—'}</td>
                    <td>{item.ai_priority_score ?? '—'}</td>
                    <td>
                      <span
                        className={`badge ${
                          item.status === 'active'
                            ? 'badge-healthy'
                            : item.status === 'ai_selected'
                              ? 'badge-blue'
                              : item.status === 'holding'
                                ? 'badge-green'
                                : 'badge-disabled'
                        }`}
                      >
                        {item.status === 'active'
                          ? '活跃'
                          : item.status === 'ai_selected'
                            ? 'AI 选中'
                            : item.status === 'holding'
                              ? '持仓'
                              : item.status === 'expired'
                                ? '已过期'
                                : item.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
