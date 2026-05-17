import { BrowserRouter, Routes, Route } from 'react-router-dom';
import NavLayout from './components/NavLayout';
import DashboardPage from './pages/DashboardPage';
import ProviderPage from './pages/ProviderPage';
import MarketScanPage from './pages/MarketScanPage';
import WatchlistPage from './pages/WatchlistPage';
import StrategyPage from './pages/StrategyPage';
import PaperTradingPage from './pages/PaperTradingPage';
import ReportPage from './pages/ReportPage';
import StockAnalysisPage from './pages/StockAnalysisPage';
import './App.css';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<NavLayout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/providers" element={<ProviderPage />} />
          <Route path="/scan" element={<MarketScanPage />} />
          <Route path="/watchlist" element={<WatchlistPage />} />
          <Route path="/strategies" element={<StrategyPage />} />
          <Route path="/paper-trading" element={<PaperTradingPage />} />
          <Route path="/reports" element={<ReportPage />} />
          <Route path="/stock/:code?" element={<StockAnalysisPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
