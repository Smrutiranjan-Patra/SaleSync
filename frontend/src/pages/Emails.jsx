import { useState } from 'react';
import { Link } from 'react-router-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { fetcher } from '../api/client';
import { Empty, ErrorBox, Modal, Pagination, Spinner, StatusBadge } from '../components/ui';
import { dateTime } from '../format';

const PAGE_SIZE = 20;

export default function Emails() {
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(null);
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['emails', page],
    queryFn: () => fetcher('/emails', { page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
    refetchInterval: 15000,
  });
  const { data: config } = useQuery({ queryKey: ['config'], queryFn: () => fetcher('/config'), staleTime: Infinity });
  const mailpit = config?.mail_ui_url;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Email log</h1>
          <p className="muted">
            Every notification the system sent, and whether it was delivered.
            {mailpit && (
              <>
                {' '}
                Test emails are delivered to the{' '}
                <a href={mailpit} target="_blank" rel="noreferrer">
                  Mailpit inbox
                </a>
                .
              </>
            )}
          </p>
        </div>
      </div>
      <div className="card card-flush">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorBox error={error} onRetry={refetch} />
        ) : data.items.length === 0 ? (
          <Empty>No emails sent yet. Create an order above the approval limit to trigger one.</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Sent</th>
                <th>To</th>
                <th>Subject</th>
                <th>Order</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((e) => (
                <tr key={e.id} className="row-link" onClick={() => setOpen(e)}>
                  <td className="small muted">{dateTime(e.created_at)}</td>
                  <td>{e.recipient}</td>
                  <td>{e.subject}</td>
                  <td>
                    {e.order_id && (
                      <Link to={`/orders/${e.order_id}`} onClick={(ev) => ev.stopPropagation()}>
                        View
                      </Link>
                    )}
                  </td>
                  <td>
                    <StatusBadge status={e.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}

      {open && (
        <Modal title={open.subject} onClose={() => setOpen(null)} wide>
          <p className="small muted">
            To {open.recipient} · {dateTime(open.created_at)} · <StatusBadge status={open.status} />
          </p>
          {open.error && <div className="alert alert-error">Delivery failed: {open.error}</div>}
          <pre className="email-body">{open.body}</pre>
        </Modal>
      )}
    </div>
  );
}
