import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, errorMessage, fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import DecisionModal from '../components/DecisionModal';
import { ErrorBox, Spinner, StatusBadge, useToast } from '../components/ui';
import { dateTime, money } from '../format';

function Timeline({ order }) {
  const a = order.approval;
  const events = [
    { label: `Created by ${order.created_by_name}`, at: order.created_at, tone: 'done' },
  ];
  if (a) {
    events.push({ label: 'Sent for manager approval (stock reserved)', at: a.requested_at, tone: 'done' });
    if (a.status === 'APPROVED') {
      events.push({ label: `Approved by ${a.decided_by_name}`, at: a.decided_at, tone: 'success', note: a.comment });
    } else if (a.status === 'REJECTED') {
      events.push({ label: `Rejected by ${a.decided_by_name}`, at: a.decided_at, tone: 'danger', note: a.comment });
    } else if (order.status === 'CANCELLED') {
      events.push({ label: 'Cancelled by requester (stock released)', at: order.updated_at, tone: 'danger' });
    } else {
      events.push({ label: 'Waiting for a manager decision', tone: 'pending' });
    }
  }
  if (order.status === 'COMPLETED') {
    events.push({ label: 'Completed — stock deducted', at: order.completed_at, tone: 'success' });
  }
  return (
    <ol className="timeline">
      {events.map((e, i) => (
        <li key={i} className={`timeline-${e.tone}`}>
          <div className="strong">{e.label}</div>
          {e.at && <div className="muted small">{dateTime(e.at)}</div>}
          {e.note && <div className="timeline-note">“{e.note}”</div>}
        </li>
      ))}
    </ol>
  );
}

function OrderEmails({ orderId }) {
  const { data } = useQuery({
    queryKey: ['emails', { orderId }],
    queryFn: () => fetcher('/emails', { order_id: orderId, page_size: 20 }),
  });
  if (!data?.items.length) return <p className="muted small">No emails sent for this order.</p>;
  return (
    <ul className="email-list">
      {data.items.map((e) => (
        <li key={e.id}>
          <StatusBadge status={e.status} /> <span className="small">{e.recipient}</span>
          <div className="muted small">
            {e.subject} · {dateTime(e.created_at)}
          </div>
        </li>
      ))}
    </ul>
  );
}

export default function OrderDetail() {
  const { id } = useParams();
  const { user, hasRole } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const [decision, setDecision] = useState(null);

  const { data: order, isLoading, error, refetch } = useQuery({
    queryKey: ['order', id],
    queryFn: () => fetcher(`/orders/${id}`),
  });

  const cancel = useMutation({
    mutationFn: () => api.post(`/orders/${id}/cancel`),
    onSuccess: () => {
      ['order', 'orders', 'products', 'dashboard', 'approvals'].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      toast('Order cancelled and stock released');
    },
    onError: (err) => toast(errorMessage(err), 'error'),
  });

  if (isLoading) return <Spinner />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;

  const pending = order.status === 'PENDING_APPROVAL';
  const isOwner = order.created_by_id === user.id;
  const canDecide = pending && hasRole('admin', 'manager') && !isOwner;
  const canCancel = pending && (isOwner || hasRole('admin'));

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <Link to="/orders" className="back-link">
            ← Orders
          </Link>
          <h1>
            {order.order_number} <StatusBadge status={order.status} />
          </h1>
          <p className="muted">
            Created {dateTime(order.created_at)} by {order.created_by_name}
          </p>
        </div>
        <div className="header-actions">
          {canCancel && (
            <button
              className="btn btn-danger-ghost"
              disabled={cancel.isPending}
              onClick={() => window.confirm('Cancel this order and release its reserved stock?') && cancel.mutate()}
            >
              Cancel order
            </button>
          )}
          {canDecide && (
            <>
              <button className="btn btn-danger" onClick={() => setDecision('reject')}>
                Reject
              </button>
              <button className="btn btn-success" onClick={() => setDecision('approve')}>
                Approve
              </button>
            </>
          )}
        </div>
      </div>

      {pending && isOwner && hasRole('admin', 'manager') && (
        <div className="alert alert-info">You created this order, so another manager or an admin must approve it.</div>
      )}

      <div className="grid-main-side">
        <section className="card card-flush">
          <table className="table">
            <thead>
              <tr>
                <th>Product</th>
                <th className="num">Unit price</th>
                <th className="num">Qty</th>
                <th className="num">Line total</th>
              </tr>
            </thead>
            <tbody>
              {order.items.map((i) => (
                <tr key={i.id}>
                  <td>
                    <div className="strong">{i.product_name}</div>
                    <div className="muted small mono">{i.product_sku}</div>
                  </td>
                  <td className="num">{money(i.unit_price)}</td>
                  <td className="num">{i.quantity}</td>
                  <td className="num">{money(i.line_total)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={3} className="num strong">
                  Total
                </td>
                <td className="num strong total-cell">{money(order.total_amount)}</td>
              </tr>
            </tfoot>
          </table>
          {order.notes && (
            <div className="notes">
              <span className="muted small">Notes</span>
              <p>{order.notes}</p>
            </div>
          )}
        </section>

        <aside>
          <section className="card">
            <h2>Customer</h2>
            <div className="strong">{order.customer_name}</div>
            <div className="muted small">{order.customer_email || 'No email on file'}</div>
          </section>
          <section className="card">
            <h2>Progress</h2>
            <Timeline order={order} />
          </section>
          {hasRole('admin', 'manager') && (
            <section className="card">
              <h2>Notifications</h2>
              <OrderEmails orderId={order.id} />
            </section>
          )}
        </aside>
      </div>

      {decision && <DecisionModal order={order} action={decision} onClose={() => setDecision(null)} />}
    </div>
  );
}
