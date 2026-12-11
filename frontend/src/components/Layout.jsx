import { NavLink, Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { ROLE_LABELS } from '../format';

const NAV = [
  { to: '/', label: 'Dashboard', icon: '▦', end: true },
  { to: '/orders', label: 'Sales orders', icon: '🧾' },
  { to: '/approvals', label: 'Approvals', icon: '✓', roles: ['admin', 'manager'], badge: true },
  { to: '/products', label: 'Products & stock', icon: '📦' },
  { to: '/customers', label: 'Customers', icon: '👥' },
  { to: '/emails', label: 'Email log', icon: '✉', roles: ['admin', 'manager'] },
  { to: '/users', label: 'Users', icon: '⚙', roles: ['admin'] },
];

export default function Layout() {
  const { user, logout, hasRole } = useAuth();
  const isApprover = hasRole('admin', 'manager');
  const { data: pending } = useQuery({
    queryKey: ['approvals', 'PENDING', 'count'],
    queryFn: () => fetcher('/approvals', { status: 'PENDING', page_size: 1 }),
    enabled: isApprover,
    refetchInterval: 30000,
  });

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">▲</span>
          <div>
            <div className="brand-name">Sales & Inventory</div>
            <div className="brand-sub">Management System</div>
          </div>
        </div>
        <nav>
          {NAV.filter((n) => !n.roles || n.roles.includes(user.role)).map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className="nav-link">
              <span className="nav-icon" aria-hidden="true">
                {n.icon}
              </span>
              {n.label}
              {n.badge && pending?.total > 0 && <span className="nav-badge">{pending.total}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-user">
          <div className="avatar">{user.full_name.charAt(0)}</div>
          <div className="sidebar-user-info">
            <div className="sidebar-user-name">{user.full_name}</div>
            <div className="sidebar-user-role">{ROLE_LABELS[user.role]}</div>
          </div>
          <button className="btn btn-sm btn-ghost-dark" onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
