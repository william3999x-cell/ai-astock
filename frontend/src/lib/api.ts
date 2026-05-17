/* eslint-disable @typescript-eslint/no-explicit-any */

const API_BASE = '/api';

// ---------- Response types ----------

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  error?: any;
  message?: string;
}

export interface DashboardOverview {
  provider_health: {
    healthy: number;
    degraded: number;
    failed: number;
    disabled: number;
  };
  data_sync: {
    today: boolean;
    last_sync_time: string | null;
  };
  scan_batch_count: number;
  watchlist_count: number;
  ai_decision_count: number;
  paper_account_summary: {
    total_value: number;
    total_return: number;
  };
}

export interface ProviderHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'failed' | 'disabled';
  last_check_time: string | null;
  consecutive_failures: number;
  details?: string;
}

export interface ScanRun {
  id: number;
  date: string;
  status: string;
  total_stocks: number;
  candidates_count: number;
  candidates?: Array<{
    stock_code: string;
    stock_name: string;
    score: number;
    reason: string;
  }>;
}

export interface WatchlistItem {
  stock_code: string;
  stock_name: string;
  source_type: string;
  score: number;
  ai_priority_score: number;
  status: string;
  reason?: string;
  updated_at?: string;
}

export interface StrategyInfo {
  id: number;
  name: string;
  status: string;
  version: string;
  description: string;
  updated_at?: string;
  signals?: StrategySignal[];
}

export interface StrategySignal {
  stock_code: string;
  stock_name: string;
  action: string;
  confidence: number;
  created_at: string;
}

export interface PaperAccount {
  id: number;
  name: string;
  account_value: number;
  cash: number;
  total_return: number;
  updated_at?: string;
}

export interface Position {
  stock_code: string;
  stock_name: string;
  quantity: number;
  cost_price: number;
  current_price: number;
  market_value: number;
  return_pct: number;
}

export interface Order {
  id: number;
  stock_code: string;
  stock_name: string;
  direction: 'buy' | 'sell';
  price: number;
  quantity: number;
  status: string;
  created_at: string;
}

export interface Trade {
  id: number;
  stock_code: string;
  stock_name: string;
  direction: 'buy' | 'sell';
  price: number;
  quantity: number;
  amount: number;
  trade_time: string;
}

export interface Report {
  id: number;
  title: string;
  type: string;
  created_at: string;
  content?: string;
}

export interface StockAnalysis {
  stock_code: string;
  stock_name: string;
  technical_indicators?: Record<string, number>;
  signals?: Array<{
    action: string;
    confidence: number;
    reason: string;
  }>;
  basic_info?: Record<string, any>;
}

// ---------- Fetch helper ----------

async function fetchJSON<T>(
  url: string,
  options?: RequestInit,
): Promise<ApiResponse<T>> {
  try {
    const resp = await fetch(`${API_BASE}${url}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });
    if (!resp.ok) {
      const text = await resp.text().catch(() => '');
      return {
        success: false,
        data: null as T,
        error: `HTTP ${resp.status}: ${resp.statusText}`,
        message: text,
      };
    }
    return resp.json();
  } catch (err: any) {
    return {
      success: false,
      data: null as T,
      error: err.message || '网络连接失败',
    };
  }
}

// ---------- API methods ----------

export const api = {
  getDashboard: () => fetchJSON<DashboardOverview>('/dashboard/overview'),
  getProviderHealth: () => fetchJSON<ProviderHealth[]>('/providers/health'),
  getScanRuns: () => fetchJSON<ScanRun[]>('/market-scan/runs'),
  getWatchlist: (params?: string) =>
    fetchJSON<WatchlistItem[]>(`/watchlist${params ? `?${params}` : ''}`),
  getStrategies: () => fetchJSON<StrategyInfo[]>('/strategies'),
  getPaperAccounts: () => fetchJSON<PaperAccount[]>('/paper-trading/accounts'),
  getPaperPositions: (accountId: number) =>
    fetchJSON<Position[]>(
      `/paper-trading/positions?account_id=${accountId}`,
    ),
  getPaperOrders: (accountId: number) =>
    fetchJSON<Order[]>(`/paper-trading/orders?account_id=${accountId}`),
  getPaperTrades: (accountId: number) =>
    fetchJSON<Trade[]>(`/paper-trading/trades?account_id=${accountId}`),
  getReports: () => fetchJSON<Report[]>('/reports'),
  getStockAnalysis: (code: string) =>
    fetchJSON<StockAnalysis>(`/stocks/${code}/analysis`),
  runSync: () =>
    fetchJSON<{ message: string }>('/data-sync/run', { method: 'POST' }),
  runScan: () =>
    fetchJSON<{ message: string }>('/market-scan/run', { method: 'POST' }),
};

// ---------- Format helpers ----------

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export function formatPercent(v: number | null | undefined): string {
  if (v == null) return '—';
  const sign = v >= 0 ? '+' : '';
  return `${sign}${(v * 100).toFixed(2)}%`;
}

export function formatMoney(v: number | null | undefined): string {
  if (v == null) return '—';
  return `¥${v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
