import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { fetcher, setExpiredHandler } from '../api/client';

function formatDate(iso) {
  return iso ? new Date(iso).toLocaleString('en-IN', { dateStyle: 'long', timeStyle: 'short' }) : null;
}

/** Shows an "expired" page once the deployment's APP_EXPIRES_AT date has passed. */
export default function ExpiryGate({ children }) {
  const [expiredByApi, setExpiredByApi] = useState(false);
  useEffect(() => setExpiredHandler(() => setExpiredByApi(true)), []);

  const { data } = useQuery({
    queryKey: ['status'],
    queryFn: () => fetcher('/status'),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });

  if (!expiredByApi && !data?.expired) return children;

  return (
    <div className="login-page">
      <div className="login-card expired-card">
        <div className="brand brand-light">
          <span className="brand-mark">▲</span>
          <div>
            <div className="brand-name">SaleSync</div>
            <div className="brand-sub">Sales & Inventory</div>
          </div>
        </div>
        <h1>This demo has ended</h1>
        <p className="muted">
          {data?.expires_at
            ? `SaleSync was available until ${formatDate(data.expires_at)}.`
            : 'This SaleSync deployment is no longer available.'}{' '}
          Please contact the owner if you need access.
        </p>
      </div>
    </div>
  );
}
