const moneyFormat = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 2,
});
const compactFormat = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  notation: 'compact',
  maximumFractionDigits: 1,
});

export const money = (v) => moneyFormat.format(Number(v || 0));
export const compactMoney = (v) => compactFormat.format(Number(v || 0));
export const number = (v) => Number(v || 0).toLocaleString('en-IN');

/** The API sends naive UTC timestamps; show them in the viewer's time zone. */
export function parseUtc(value) {
  if (!value) return null;
  return new Date(/([zZ]|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
}

export function dateTime(value) {
  const d = parseUtc(value);
  return d ? d.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '—';
}

export function shortDay(isoDate) {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric' });
}

export const STATUS_LABELS = {
  PENDING_APPROVAL: 'Pending approval',
  COMPLETED: 'Completed',
  REJECTED: 'Rejected',
  CANCELLED: 'Cancelled',
  PENDING: 'Pending',
  APPROVED: 'Approved',
  SENT: 'Sent',
  FAILED: 'Failed',
  INITIAL: 'Opening stock',
  ADJUSTMENT: 'Adjustment',
  SALE: 'Sale',
};

export const ROLE_LABELS = { admin: 'Admin', manager: 'Manager', sales: 'Sales' };
