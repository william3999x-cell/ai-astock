import { useEffect, useState, useCallback } from 'react';
import { api, ScanRun, formatTime } from '../lib/api';

export default function MarketScanPage() {
  const [runs, setRuns] = useState<ScanRun[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [scanMsg, setScanMsg] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await api.getScanRuns();
    if (res.success) {
      setRuns(res.data);
    } else {
      setError(res.error || '获取扫描记录失败');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleScan = async () => {
    setScanning(true);
    setScanMsg(null);
    const res = await api.runScan();
    if (res.success) {
      setScanMsg(res.data?.message || '扫描触发成功');
      setTimeout(() => fetchData(), 1000);
    } else {
      setScanMsg(res.error || '扫描触发失败');
    }
    setScanning(false);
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

  const empty = !runs || runs.length === 0;

  return (
    <div>
      <div className="page-header">
        <h2>全市场扫描</h2>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {scanMsg && (
            <span style={{ fontSize: 13, color: '#666' }}>{scanMsg}</span>
          )}
          <button className="btn btn-primary" disabled={scanning} onClick={handleScan}>
            {scanning ? '扫描中...' : '触发扫描'}
          </button>
        </div>
      </div>

      {empty && (
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>暂无扫描记录</div>
          <div style={{ fontSize: 13, marginTop: 8 }}>
            点击「触发扫描」开始全市场扫描
          </div>
        </div>
      )}

      {!empty && (
        <div className="card">
          <div className="card-title">扫描批次</div>
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>日期</th>
                  <th>状态</th>
                  <th>扫描股票数</th>
                  <th>候选数</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {runs!.map((run) => (
                  <>
                    <tr key={run.id}>
                      <td>{run.date || formatTime(run.date)}</td>
                      <td>
                        <span
                          className={`badge ${
                            run.status === 'completed'
                              ? 'badge-green'
                              : run.status === 'running'
                                ? 'badge-blue'
                                : 'badge-orange'
                          }`}
                        >
                          {run.status === 'completed'
                            ? '完成'
                            : run.status === 'running'
                              ? '运行中'
                              : run.status || '未知'}
                        </span>
                      </td>
                      <td>{run.total_stocks}</td>
                      <td>{run.candidates_count}</td>
                      <td>
                        <button
                          className="btn"
                          style={{ padding: '3px 10px', fontSize: 12 }}
                          onClick={() =>
                            setExpandedId(expandedId === run.id ? null : run.id)
                          }
                        >
                          {expandedId === run.id ? '收起' : '详情'}
                        </button>
                      </td>
                    </tr>
                    {expandedId === run.id && (
                      <tr key={`${run.id}-detail`}>
                        <td colSpan={5} style={{ background: '#fafafa' }}>
                          {run.candidates && run.candidates.length > 0 ? (
                            <div>
                              <div style={{ fontWeight: 600, marginBottom: 8, fontSize: 13 }}>
                                候选股票
                              </div>
                              <div className="table-wrapper">
                                <table>
                                  <thead>
                                    <tr>
                                      <th>代码</th>
                                      <th>名称</th>
                                      <th>评分</th>
                                      <th>理由</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {run.candidates.map((c) => (
                                      <tr key={c.stock_code}>
                                        <td>{c.stock_code}</td>
                                        <td>{c.stock_name}</td>
                                        <td>{c.score}</td>
                                        <td style={{ fontSize: 13 }}>{c.reason}</td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                              </div>
                            </div>
                          ) : (
                            <div style={{ color: '#999', fontSize: 13 }}>
                              暂无候选详情数据
                            </div>
                          )}
                        </td>
                      </tr>
                    )}
                  </>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!empty && runs!.some((r) => r.status === 'running') && (
        <div className="warning-banner">
          有扫描批次正在运行中，部分数据可能尚未完成。
        </div>
      )}
    </div>
  );
}
