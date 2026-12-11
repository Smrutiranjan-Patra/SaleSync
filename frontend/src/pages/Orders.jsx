import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Empty, ErrorBox, Pagination, Spinner, StatusBadge, useDebounced } from '../components/ui';
import { dateTime, money, STATUS_LABELS } from '../format';

const PAGE_SIZE = 15;
const STATUSES = ['', 'PENDING_APPROVAL', 'COMPLETED', 'REJECTED', 'CANCELLED'];

export default function Orders() {
  const { hasRole } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const status = params.get('status') || '';
  const customerId = params.get('customer_id') || undefined;
  const [search, setSearch] = useState('');
  const [mine, setMine] = useState(false);
  const [page, setPage] = useState(1);
  const term = useDebounced(search);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['orders', { status, term, page, mine, customerId }],
    queryFn: () =>
      fetcher('/orders', {
        status: status || undefined,
        search: term || undefined,
        customer_id: customerId,
        mine: mine || undefined,
        page,
        page_size: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
  });

  const setStatus = (s) => {
    const next = new URLSearchParams(params);
    if (s) next.set('status', s);
    else next.delete('status');
    setParams(next);
    setPage(1);
  };

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Sales orders</h1>
          {!hasRole('admin', 'manager') && <p className="muted">Orders you have created.</p>}
        </div>
        <Link to="/orders/new" className="btn btn-primary">
          + New order
        </Link>
      </div>

      <div className="tabs">
        {STATUSES.map((s) => (
          <button key={s || 'all'} className={`tab ${status === s ? 'active' : ''}`} onClick={() => setStatus(s)}>
            {s ? STATUS_LABELS[s] : 'All'}
          </button>
        ))}
      </div>

      <div className="toolbar">
        <input
          className="search"
          placeholder="Search order number or customer…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
        {hasRole('admin', 'manager') && (
          <label className="checkbox">
            <input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Only my orders
          </label>
        )}
        {customerId && (
          <button
            className="btn btn-sm"
            onClick={() => {
              const next = new URLSearchParams(params);
              next.delete('customer_id');
              setParams(next);
            }}
          >
            Customer filter ×
          </button>
        )}
      </div>

      <div className="card card-flush">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorBox error={error} onRetry={refetch} />
        ) : data.items.length === 0 ? (
          <Empty>No orders found.</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Order</th>
                <th>Customer</th>
                <th>Created by</th>
                <th className="num">Items</th>
                <th className="num">Total</th>
                <th>Status</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((o) => (
                <tr key={o.id} className="row-link" onClick={() => navigate(`/orders/${o.id}`)}>
                  <td className="mono strong">{o.order_number}</td>
                  <td>{o.customer_name}</td>
                  <td>{o.created_by_name}</td>
                  <td className="num">{o.item_count}</td>
                  <td className="num strong">{money(o.total_amount)}</td>
                  <td>
                    <StatusBadge status={o.status} />
                  </td>
                  <td className="small muted">{dateTime(o.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}
    </div>
  );
}
