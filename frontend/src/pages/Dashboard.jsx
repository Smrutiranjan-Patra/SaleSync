import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Empty, ErrorBox, Spinner, StatusBadge } from '../components/ui';
import { compactMoney, dateTime, money, number, shortDay, STATUS_LABELS } from '../format';

const STATUS_ORDER = ['COMPLETED', 'PENDING_APPROVAL', 'REJECTED', 'CANCELLED'];

function Tile({ label, value, sub, tone, to }) {
  const body = (
    <>
      <div className="tile-label">{label}</div>
      <div className="tile-value">{value}</div>
      {sub && <div className="tile-sub">{sub}</div>}
    </>
  );
  return to ? (
    <Link to={to} className={`tile tile-link ${tone || ''}`}>
      {body}
    </Link>
  ) : (
    <div className={`tile ${tone || ''}`}>{body}</div>
  );
}

function SalesChart({ days }) {
  const max = Math.max(...days.map((d) => d.amount), 1);
  return (
    <div className="bar-chart" role="img" aria-label="Sales over the last 7 days">
      {days.map((d) => (
        <div key={d.day} className="bar-col" title={`${d.day}: ${money(d.amount)} from ${d.orders} orders`}>
          <div className="bar-value">{d.amount ? compactMoney(d.amount) : ''}</div>
          <div className="bar-track">
            <div className="bar" style={{ height: `${(d.amount / max) * 100}%` }} />
          </div>
          <div className="bar-label">{shortDay(d.day)}</div>
        </div>
      ))}
    </div>
  );
}

function StatusBars({ counts }) {
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  if (!total) return <Empty>No orders yet.</Empty>;
  return (
    <div className="hbars">
      {STATUS_ORDER.map((s) => (
        <div key={s} className="hbar-row">
          <span className="hbar-label">{STATUS_LABELS[s]}</span>
          <div className="hbar-track">
            <div className={`hbar hbar-${s.toLowerCase()}`} style={{ width: `${(counts[s] / total) * 100}%` }} />
          </div>
          <span className="hbar-value">{counts[s]}</span>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const { user, hasRole } = useAuth();
  const navigate = useNavigate();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => fetcher('/dashboard'),
    refetchInterval: 60000,
  });

  if (isLoading) return <Spinner />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;

  const decided = data.approvals_approved + data.approvals_rejected;
  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Welcome back, {user.full_name.split(' ')[0]}</h1>
          <p className="muted">
            {data.scope === 'mine' ? 'Figures for your own orders.' : 'Figures for all orders.'} Orders above{' '}
            {money(data.approval_threshold)} need manager approval.
          </p>
        </div>
        <Link to="/orders/new" className="btn btn-primary">
          + New order
        </Link>
      </div>

      <div className="tiles">
        <Tile label="Total sales" value={money(data.total_sales)} sub={`${data.completed_orders} completed orders`} />
        <Tile
          label="Pending approvals"
          value={data.pending_approvals}
          sub="Stock reserved"
          tone={data.pending_approvals ? 'tone-warn' : ''}
          to={hasRole('admin', 'manager') ? '/approvals' : '/orders?status=PENDING_APPROVAL'}
        />
        <Tile
          label="Approval decisions"
          value={`${data.approvals_approved} / ${data.approvals_rejected}`}
          sub={decided ? `approved / rejected (${Math.round((data.approvals_approved / decided) * 100)}% approved)` : 'approved / rejected'}
        />
        <Tile
          label="Inventory value"
          value={compactMoney(data.inventory_value)}
          sub={`${number(data.total_units_in_stock)} units · ${number(data.reserved_units)} reserved`}
        />
        <Tile
          label="Low stock"
          value={data.low_stock.length}
          sub={`of ${data.active_products} active products`}
          tone={data.low_stock.length ? 'tone-danger' : ''}
          to="/products?low_stock=1"
        />
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Sales, last 7 days</h2>
          <SalesChart days={data.sales_last_7_days} />
        </section>
        <section className="card">
          <h2>Orders by status</h2>
          <StatusBars counts={data.orders_by_status} />
        </section>
      </div>

      <div className="grid-2">
        <section className="card">
          <div className="card-header">
            <h2>Recent orders</h2>
            <Link to="/orders">View all</Link>
          </div>
          {data.recent_orders.length === 0 ? (
            <Empty>No orders yet. Create the first one.</Empty>
          ) : (
            <table className="table">
              <tbody>
                {data.recent_orders.map((o) => (
                  <tr key={o.id} className="row-link" onClick={() => navigate(`/orders/${o.id}`)}>
                    <td>
                      <div className="strong">{o.order_number}</div>
                      <div className="muted small">{o.customer_name}</div>
                    </td>
                    <td className="muted small">{dateTime(o.created_at)}</td>
                    <td className="num">{money(o.total_amount)}</td>
                    <td>
                      <StatusBadge status={o.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
        <section className="card">
          <div className="card-header">
            <h2>Low stock</h2>
            <Link to="/products?low_stock=1">Manage stock</Link>
          </div>
          {data.low_stock.length === 0 ? (
            <Empty>All products are above their reorder level.</Empty>
          ) : (
            <table className="table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th className="num">Available</th>
                  <th className="num">Reorder at</th>
                </tr>
              </thead>
              <tbody>
                {data.low_stock.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <div className="strong">{p.name}</div>
                      <div className="muted small">{p.sku}</div>
                    </td>
                    <td className={`num ${p.available_qty === 0 ? 'text-danger' : 'text-warn'}`}>
                      {p.available_qty}
                      {p.reserved_qty > 0 && <span className="muted small"> ({p.reserved_qty} reserved)</span>}
                    </td>
                    <td className="num">{p.reorder_level}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </div>
  );
}
