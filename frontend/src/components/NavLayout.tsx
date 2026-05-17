import { NavLink, Outlet } from 'react-router-dom';

const navItems = [
  { path: '/', label: '首页仪表盘' },
  { path: '/providers', label: '数据源状态' },
  { path: '/scan', label: '全市场扫描' },
  { path: '/watchlist', label: '观察池' },
  { path: '/strategies', label: '策略库' },
  { path: '/paper-trading', label: '模拟盘' },
  { path: '/reports', label: '报告中心' },
  { path: '/stock', label: '个股分析' },
];

export default function NavLayout() {
  return (
    <div className="app-layout">
      <nav className="sidebar">
        <div className="sidebar-logo">A股 AI 策略投研工作台</div>
        <div className="sidebar-nav">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `sidebar-link${isActive ? ' active' : ''}`
              }
            >
              <span>{item.label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  );
}
