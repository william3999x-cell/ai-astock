import { useEffect, useState, useCallback } from 'react';
import { api, DashboardOverview, formatTime, formatMoney, formatPercent } from '../lib/api';

export default function DashboardPage() {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await api.getDashboard();
    if (res.success) {
      setData(res.data);
    } else {
      setError(res.error || '获取仪表盘数据失败');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleSync = async () => {
    setSyncing(true);
    setSyncMsg(null);
    const res = await api.runSync();
    if (res.success) {
      setSyncMsg(res.data?.message || '同步触发成功');
      fetchData();
    } else {
      setSyncMsg(res.error || '同步触发失败');
    }
    setSyncing(false);
  };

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
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>无法加载仪表盘数据</div>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="empty-state">
        <div className="empty-icon">--</div>
        <div>暂无仪表盘数据</div>
      </div>
    );
  }

  const hasSyncWarning =
    data.data_sync && data.data_sync.today === false;

  return (
    <div>
      <div className="page-header">
        <h2>首页仪表盘</h2>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {syncMsg && (
            <span style={{ fontSize: 13, color: '#666' }}>{syncMsg}</span>
          )}
          <button className="btn" disabled={syncing} onClick={handleSync}>
            {syncing ? '同步中...' : '手动同步'}
          </button>
        </div>
      </div>

      {hasSyncWarning && (
        <div className="warning-banner">
          今日数据尚未同步。部分数据可能不是最新。
        </div>
      )}

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-value">{data.provider_health?.healthy ?? 0}</div>
          <div className="stat-label">数据源健康</div>
        </div>
        <div className="stat-card">
          <div className={`stat-value ${data.data_sync?.today ? 'green' : 'orange'}`}>
            {data.data_sync?.today ? '已同步' : '未同步'}
          </div>
          <div className="stat-label">今日同步</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{data.scan_batch_count ?? 0}</div>
          <div className="stat-label">扫描批次</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{data.watchlist_count ?? 0}</div>
          <div className="stat-label">观察池</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{data.ai_decision_count ?? 0}</div>
          <div className="stat-label">AI 决策</div>
        </div>
        <div className="stat-card">
          <div className="stat-value green">
            {formatPercent(data.paper_account_summary?.total_return)}
          </div>
          <div className="stat-label">模拟盘总收益</div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">Provider 健康摘要</div>
        <table>
          <thead>
            <tr>
              <th>状态</th>
              <th>数量</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><span className="badge badge-healthy">健康</span></td>
              <td>{data.provider_health?.healthy ?? 0}</td>
            </tr>
            <tr>
              <td><span className="badge badge-degraded">降级</span></td>
              <td>{data.provider_health?.degraded ?? 0}</td>
            </tr>
            <tr>
              <td><span className="badge badge-failed">失败</span></td>
              <td>{data.provider_health?.failed ?? 0}</td>
            </tr>
            <tr>
              <td><span className="badge badge-disabled">禁用</span></td>
              <td>{data.provider_health?.disabled ?? 0}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="card">
        <div className="card-title">数据同步</div>
        <div className="account-detail">
          <span className="label">最近同步时间</span>
          <span className="value">{formatTime(data.data_sync?.last_sync_time)}</span>
        </div>
      </div>

      <div className="card">
        <div className="card-title">参考信息</div>
        <div style={{ fontSize: 13, color: '#999', lineHeight: 1.6 }}>
          <p>模拟盘总资产：{formatMoney(data.paper_account_summary?.total_value)}</p>
          <p>观察池数量反映当前候选标的数</p>
        </div>
      </div>
    </div>
  );
}
