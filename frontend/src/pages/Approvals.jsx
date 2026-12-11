import { useState } from 'react';
import { Link } from 'react-router-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import DecisionModal from '../components/DecisionModal';
import { Empty, ErrorBox, Pagination, Spinner } from '../components/ui';
import { dateTime, money } from '../format';

const TABS = [
  { status: 'PENDING', label: 'Waiting for decision' },
  { status: 'APPROVED', label: 'Approved' },
  { status: 'REJECTED', label: 'Rejected' },
];
const PAGE_SIZE = 15;

export default function Approvals() {
  const { user } = useAuth();
  const [status, setStatus] = useState('PENDING');
  const [page, setPage] = useState(1);
  const [decision, setDecision] = useState(null); // {order, action}

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['approvals', status, page],
    queryFn: () => fetcher('/approvals', { status, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  const pending = status === 'PENDING';

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Approvals</h1>
          <p className="muted">Orders above the approval limit. Their stock stays reserved until you decide.</p>
        </div>
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t.status}
            className={`tab ${status === t.status ? 'active' : ''}`}
            onClick={() => {
              setStatus(t.status);
              setPage(1);
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="card card-flush">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorBox error={error} onRetry={refetch} />
        ) : data.items.length === 0 ? (
          <Empty>{pending ? 'Nothing waiting for approval. 🎉' : 'No decisions yet.'}</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Order</th>
                <th>Customer</th>
                <th>Requested by</th>
                <th className="num">Total</th>
                <th>{pending ? 'Requested' : 'Decision'}</th>
                <th className="actions">{pending ? 'Actions' : ''}</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((o) => {
                const own = o.created_by_id === user.id;
                return (
                  <tr key={o.id}>
                    <td>
                      <Link to={`/orders/${o.id}`} className="mono strong">
                        {o.order_number}
                      </Link>
                      <div className="muted small">{o.item_count} item(s)</div>
                    </td>
                    <td>{o.customer_name}</td>
                    <td>{o.created_by_name}</td>
                    <td className="num strong">{money(o.total_amount)}</td>
                    <td className="small">
                      {pending ? (
                        dateTime(o.approval.requested_at)
                      ) : (
                        <>
                          <div>
                            {o.approval.decided_by_name} · {dateTime(o.approval.decided_at)}
                          </div>
                          {o.approval.comment && <div className="muted">“{o.approval.comment}”</div>}
                        </>
                      )}
                    </td>
                    <td className="actions">
                      {pending &&
                        (own ? (
                          <span className="muted small">Your order — another approver must decide</span>
                        ) : (
                          <>
                            <button className="btn btn-sm btn-danger" onClick={() => setDecision({ order: o, action: 'reject' })}>
                              Reject
                            </button>
                            <button className="btn btn-sm btn-success" onClick={() => setDecision({ order: o, action: 'approve' })}>
                              Approve
                            </button>
                          </>
                        ))}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}

      {decision && <DecisionModal {...decision} onClose={() => setDecision(null)} />}
    </div>
  );
}
