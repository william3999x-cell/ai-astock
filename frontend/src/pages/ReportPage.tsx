import { useEffect, useState, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import { api, Report, formatTime } from '../lib/api';

export default function ReportPage() {
  const [reports, setReports] = useState<Report[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [generating, setGenerating] = useState(false);
  const [genMsg, setGenMsg] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await api.getReports();
    if (res.success) {
      setReports(res.data);
    } else {
      setError(res.error || '获取报告列表失败');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleGenerate = async () => {
    setGenerating(true);
    setGenMsg(null);
    const res = await api.runSync();
    if (res.success) {
      setGenMsg('报告生成任务已提交');
      setTimeout(() => fetchData(), 1000);
    } else {
      setGenMsg(res.error || '生成触发失败');
    }
    setGenerating(false);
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

  const empty = !reports || reports.length === 0;

  return (
    <div>
      <div className="page-header">
        <h2>报告中心</h2>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {genMsg && (
            <span style={{ fontSize: 13, color: '#666' }}>{genMsg}</span>
          )}
          <button className="btn btn-primary" disabled={generating} onClick={handleGenerate}>
            {generating ? '生成中...' : '生成报告'}
          </button>
        </div>
      </div>

      {empty && (
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>暂无报告</div>
          <div style={{ fontSize: 13, marginTop: 8 }}>
            点击「生成报告」创建新的报告
          </div>
        </div>
      )}

      {!empty && (
        <div className="card">
          <div className="card-title">
            报告列表
            <span style={{ fontWeight: 400, fontSize: 13, color: '#999', marginLeft: 8 }}>
              （{reports!.length} 份）
            </span>
          </div>
          <div className="report-list">
            {reports!.map((r) => (
              <div
                key={r.id}
                className="report-item"
                onClick={() =>
                  setExpandedId(expandedId === r.id ? null : r.id)
                }
              >
                <div className="report-header">
                  <div>
                    <span className="report-title">{r.title}</span>
                    {'  '}
                    <span
                      className={`badge ${
                        r.type === 'daily'
                          ? 'badge-blue'
                          : r.type === 'biweekly'
                            ? 'badge-green'
                            : 'badge-orange'
                      }`}
                    >
                      {r.type === 'daily'
                        ? '日报'
                        : r.type === 'biweekly'
                          ? '双周'
                          : r.type || '其他'}
                    </span>
                  </div>
                  <span className="report-date">{formatTime(r.created_at)}</span>
                </div>

                {expandedId === r.id && (
                  <div className="report-body">
                    {r.content ? (
                      <div className="markdown-body">
                        <ReactMarkdown>
                          {r.content}
                        </ReactMarkdown>
                      </div>
                    ) : (
                      <div style={{ color: '#999', fontSize: 13 }}>
                        暂无报告内容
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {!empty && reports!.some((r) => !r.content) && (
        <div className="warning-banner">
          部分报告内容为空，可能仍在生成中。请稍后查看。
        </div>
      )}
    </div>
  );
}
