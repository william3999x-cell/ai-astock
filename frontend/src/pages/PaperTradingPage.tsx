import { useEffect, useState, useCallback } from 'react';
import { api, PaperAccount, Position, Order, Trade, formatMoney, formatPercent } from '../lib/api';

type TabKey = 'positions' | 'orders' | 'trades';

export default function PaperTradingPage() {
  const [accounts, setAccounts] = useState<PaperAccount[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeAccountId, setActiveAccountId] = useState<number | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>('positions');
  const [positions, setPositions] = useState<Position[] | null>(null);
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [trades, setTrades] = useState<Trade[] | null>(null);
  const [detailsLoading, setDetailsLoading] = useState(false);

  const fetchAccounts = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await api.getPaperAccounts();
    if (res.success && res.data.length > 0) {
      setAccounts(res.data);
      if (activeAccountId === null) {
        setActiveAccountId(res.data[0].id);
      }
    } else if (res.success) {
      setAccounts(res.data);
    } else {
      setError(res.error || '获取模拟盘账户失败');
    }
    setLoading(false);
  }, [activeAccountId]);

  useEffect(() => {
    fetchAccounts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fetchDetails = useCallback(async (accountId: number) => {
    setDetailsLoading(true);
    const [posRes, ordRes, tradeRes] = await Promise.all([
      api.getPaperPositions(accountId),
      api.getPaperOrders(accountId),
      api.getPaperTrades(accountId),
    ]);
    if (posRes.success) setPositions(posRes.data);
    if (ordRes.success) setOrders(ordRes.data);
    if (tradeRes.success) setTrades(tradeRes.data);
    setDetailsLoading(false);
  }, []);

  useEffect(() => {
    if (activeAccountId !== null) {
      fetchDetails(activeAccountId);
    }
  }, [activeAccountId, fetchDetails]);

  const activeAccount = accounts?.find((a) => a.id === activeAccountId) ?? null;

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
          <button className="btn retry-btn" onClick={fetchAccounts}>
            重试
          </button>
        </div>
      </div>
    );
  }

  if (!accounts || accounts.length === 0) {
    return (
      <div>
        <div className="page-header">
          <h2>模拟盘</h2>
        </div>
        <div className="empty-state">
          <div className="empty-icon">--</div>
          <div>暂无模拟盘账户</div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>模拟盘</h2>
      </div>

      <div className="accounts-grid">
        {accounts.map((acc) => (
          <div
            key={acc.id}
            className={`account-card${activeAccountId === acc.id ? ' active' : ''}`}
            onClick={() => setActiveAccountId(acc.id)}
          >
            <h4>{acc.name}</h4>
            <div className="account-detail">
              <span className="label">账户总值</span>
              <span className="value">{formatMoney(acc.account_value)}</span>
            </div>
            <div className="account-detail">
              <span className="label">可用现金</span>
              <span className="value">{formatMoney(acc.cash)}</span>
            </div>
            <div className="account-detail">
              <span className="label">总收益</span>
              <span
                className={`value ${(acc.total_return ?? 0) >= 0 ? 'text-green' : 'text-red'}`}
              >
                {formatPercent(acc.total_return)}
              </span>
            </div>
          </div>
        ))}
      </div>

      {activeAccount && (
        <div>
          <div className="tab-bar">
            {(['positions', 'orders', 'trades'] as TabKey[]).map((tab) => (
              <button
                key={tab}
                className={`tab-item${activeTab === tab ? ' active' : ''}`}
                onClick={() => setActiveTab(tab)}
              >
                {tab === 'positions' ? '持仓' : tab === 'orders' ? '委托' : '成交'}
              </button>
            ))}
          </div>

          {detailsLoading && (
            <div className="loading-container" style={{ padding: '30px 24px' }}>
              <div className="spinner" />
              <span>加载明细...</span>
            </div>
          )}

          {!detailsLoading && activeTab === 'positions' && (
            <DetailTable
              columns={['股票', '数量', '成本价', '现价', '市值', '盈亏']}
              rows={
                positions?.map((p) => ({
                  cells: [
                    <span key="code">
                      {p.stock_code}
                      <span style={{ color: '#999', marginLeft: 4 }}>{p.stock_name}</span>
                    </span>,
                    p.quantity.toLocaleString(),
                    formatMoney(p.cost_price),
                    formatMoney(p.current_price),
                    formatMoney(p.market_value),
                    <span
                      key="ret"
                      className={(p.return_pct ?? 0) >= 0 ? 'text-green' : 'text-red'}
                    >
                      {formatPercent(p.return_pct)}
                    </span>,
                  ],
                })) ?? []
              }
              emptyText="暂无持仓"
            />
          )}

          {!detailsLoading && activeTab === 'orders' && (
            <DetailTable
              columns={['股票', '方向', '价格', '数量', '状态', '时间']}
              rows={
                orders?.map((o) => ({
                  cells: [
                    <span key="code">
                      {o.stock_code}
                      <span style={{ color: '#999', marginLeft: 4 }}>{o.stock_name}</span>
                    </span>,
                    <span
                      key="dir"
                      className={o.direction === 'buy' ? 'text-green' : 'text-red'}
                    >
                      {o.direction === 'buy' ? '买入' : '卖出'}
                    </span>,
                    formatMoney(o.price),
                    o.quantity.toLocaleString(),
                    o.status,
                    o.created_at ?? '—',
                  ],
                })) ?? []
              }
              emptyText="暂无委托记录"
            />
          )}

          {!detailsLoading && activeTab === 'trades' && (
            <DetailTable
              columns={['股票', '方向', '价格', '数量', '金额', '时间']}
              rows={
                trades?.map((t) => ({
                  cells: [
                    <span key="code">
                      {t.stock_code}
                      <span style={{ color: '#999', marginLeft: 4 }}>{t.stock_name}</span>
                    </span>,
                    <span
                      key="dir"
                      className={t.direction === 'buy' ? 'text-green' : 'text-red'}
                    >
                      {t.direction === 'buy' ? '买入' : '卖出'}
                    </span>,
                    formatMoney(t.price),
                    t.quantity.toLocaleString(),
                    formatMoney(t.amount),
                    t.trade_time ?? '—',
                  ],
                })) ?? []
              }
              emptyText="暂无成交记录"
            />
          )}
        </div>
      )}
    </div>
  );
}

/* ---------- Detail table sub-component ---------- */

interface DetailTableProps {
  columns: string[];
  rows: { cells: React.ReactNode[] }[];
  emptyText: string;
}

function DetailTable({ columns, rows, emptyText }: DetailTableProps) {
  if (rows.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: '40px 0', color: '#999' }}>
        {emptyText}
      </div>
    );
  }

  return (
    <div className="card">
      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col}>{col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>
                {row.cells.map((cell, j) => (
                  <td key={j}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
