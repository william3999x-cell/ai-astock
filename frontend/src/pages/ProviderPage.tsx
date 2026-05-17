import { useEffect, useState, useCallback } from 'react';
import { api, ProviderHealth, formatTime } from '../lib/api';

const STATUS_LABELS: Record<string, string> = {
  healthy: '健康',
  degraded: '降级',
  failed: '失败',
  disabled: '禁用',
};

const STATUS_CLASSES: Record<string, string> = {
  healthy: 'badge-healthy',
  degraded: 'badge-degraded',
  failed: 'badge-failed',
  disabled: 'badge-disabled',
};

export default function ProviderPage() {
  const [providers, setProviders] = useState<ProviderHealth[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const [syncLoading, setSyncLoading] = useState<Record<string, boolean>>({});

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await api.getProviderHealth();
    if (res.success) {
      setProviders(res.data);
    } else {
      setError(res.error || '获取数据源状态失败');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleSyncAll = async () => {
    setSyncing(true);
    setSyncMsg(null);
    const res = await api.runSync();
    if (res.success) {
      setSyncMsg(res.data?.message || '全量同步触发成功');
      setTimeout(() => fetchData(), 1000);
    } else {
      setSyncMsg(res.error || '同步触发失败');
    }
    setSyncing(false);
  };

  const handleSyncOne = async (name: string) => {
    setSyncLoading((prev) => ({ ...prev, [name]: true }));
    const res = await api.runSync();
    if (res.success) {
      setSyncMsg(`${name} 同步触发成功`);
      setTimeout(() => fetchData(), 1000);
    } else {
      setSyncMsg(res.error || '同步触发失败');
    }
    setSyncLoading((prev) => ({ ...prev, [name]: false }));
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
      </div>
    );
  }

  if (!providers || providers.length === 0) {
    return (
      <div>
        <div className="page-header">
          <h2>数据源状态</h2>
        </div>
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>暂无数据源信息</div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>数据源状态</h2>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {syncMsg && (
            <span style={{ fontSize: 13, color: '#666' }}>{syncMsg}</span>
          )}
          <button className="btn btn-primary" disabled={syncing} onClick={handleSyncAll}>
            {syncing ? '同步中...' : '全量同步'}
          </button>
        </div>
      </div>

      <div className="card">
        <div className="card-title">Provider 状态列表</div>
        <div className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Provider</th>
                <th>状态</th>
                <th>最近检查时间</th>
                <th>连续失败</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p) => (
                <tr key={p.name}>
                  <td style={{ fontWeight: 600 }}>{p.name}</td>
                  <td>
                    <span className={`badge ${STATUS_CLASSES[p.status] || 'badge-disabled'}`}>
                      {STATUS_LABELS[p.status] || p.status}
                    </span>
                  </td>
                  <td>{formatTime(p.last_check_time)}</td>
                  <td>{p.consecutive_failures ?? 0}</td>
                  <td>
                    <button
                      className="btn"
                      disabled={syncLoading[p.name]}
                      onClick={() => handleSyncOne(p.name)}
                      style={{ padding: '3px 10px', fontSize: 12 }}
                    >
                      {syncLoading[p.name] ? '同步中' : '同步'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {providers.some((p) => p.status !== 'healthy') && (
        <div className="warning-banner">
          部分数据源状态异常，系统将自动使用备用数据源。如果持续失败，请检查网络或数据源配置。
        </div>
      )}
    </div>
  );
}
