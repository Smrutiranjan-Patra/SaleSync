import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { api, errorMessage, fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Empty, ErrorBox, Field, Modal, Pagination, Spinner, StatusBadge, useDebounced, useToast } from '../components/ui';
import { dateTime, money, STATUS_LABELS } from '../format';

const PAGE_SIZE = 15;

const productSchema = z.object({
  sku: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9_-]{2,50}$/, '2–50 letters, numbers, - or _'),
  name: z.string().trim().min(2, 'At least 2 characters').max(150),
  description: z.string().trim().max(2000).optional(),
  price: z.coerce.number({ message: 'Enter a price' }).min(0, 'Cannot be negative').max(9999999999),
  stock_qty: z.coerce.number().int('Whole numbers only').min(0, 'Cannot be negative'),
  reorder_level: z.coerce.number().int('Whole numbers only').min(0, 'Cannot be negative'),
  is_active: z.boolean(),
});

function ProductForm({ product, onClose }) {
  const isEdit = Boolean(product);
  const qc = useQueryClient();
  const toast = useToast();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(productSchema),
    defaultValues: {
      sku: product?.sku ?? '',
      name: product?.name ?? '',
      description: product?.description ?? '',
      price: product?.price ?? '',
      stock_qty: product?.stock_qty ?? 0,
      reorder_level: product?.reorder_level ?? 10,
      is_active: product?.is_active ?? true,
    },
  });
  const mutation = useMutation({
    mutationFn: (values) => {
      const { stock_qty, is_active, ...rest } = values;
      return isEdit
        ? api.patch(`/products/${product.id}`, { ...rest, is_active })
        : api.post('/products', { ...rest, stock_qty });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['products'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      toast(isEdit ? 'Product updated' : 'Product created');
      onClose();
    },
  });

  return (
    <Modal
      title={isEdit ? `Edit ${product.name}` : 'New product'}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" form="product-form" disabled={isSubmitting || mutation.isPending}>
            {mutation.isPending ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <form id="product-form" onSubmit={handleSubmit((v) => mutation.mutateAsync(v).catch(() => {}))} noValidate>
        <ErrorBox error={mutation.error} />
        <div className="form-grid">
          <Field label="SKU" error={errors.sku}>
            <input {...register('sku')} placeholder="e.g. LAP-001" />
          </Field>
          <Field label="Name" error={errors.name}>
            <input {...register('name')} />
          </Field>
          <Field label="Unit price (INR)" error={errors.price}>
            <input type="number" step="0.01" min="0" {...register('price')} />
          </Field>
          <Field label="Reorder level" error={errors.reorder_level} hint="Flag as low stock at or below this">
            <input type="number" min="0" {...register('reorder_level')} />
          </Field>
          {!isEdit && (
            <Field label="Opening stock" error={errors.stock_qty}>
              <input type="number" min="0" {...register('stock_qty')} />
            </Field>
          )}
        </div>
        <Field label="Description" error={errors.description}>
          <textarea rows={2} {...register('description')} />
        </Field>
        {isEdit && (
          <label className="checkbox">
            <input type="checkbox" {...register('is_active')} /> Active (available for new orders)
          </label>
        )}
        {isEdit && <p className="muted small">Change stock with “Adjust stock”, so every change is recorded.</p>}
      </form>
    </Modal>
  );
}

const adjustSchema = z.object({
  direction: z.enum(['in', 'out']),
  quantity: z.coerce.number().int('Whole numbers only').min(1, 'At least 1'),
  note: z.string().trim().min(3, 'Give a reason (at least 3 characters)').max(255),
});

function AdjustStock({ product, onClose }) {
  const qc = useQueryClient();
  const toast = useToast();
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm({ resolver: zodResolver(adjustSchema), defaultValues: { direction: 'in', quantity: 1, note: '' } });
  const mutation = useMutation({
    mutationFn: ({ direction, quantity, note }) =>
      api.post(`/products/${product.id}/stock-adjustments`, {
        quantity_change: direction === 'in' ? quantity : -quantity,
        note,
      }),
    onSuccess: ({ data }) => {
      qc.invalidateQueries({ queryKey: ['products'] });
      qc.invalidateQueries({ queryKey: ['movements', product.id] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      toast(`Stock for ${data.name} is now ${data.stock_qty}`);
      onClose();
    },
  });
  const qty = Number(watch('quantity')) || 0;
  const after = watch('direction') === 'in' ? product.stock_qty + qty : product.stock_qty - qty;

  return (
    <Modal
      title={`Adjust stock: ${product.name}`}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" form="adjust-form" disabled={mutation.isPending}>
            {mutation.isPending ? 'Saving…' : 'Apply'}
          </button>
        </>
      }
    >
      <form id="adjust-form" onSubmit={handleSubmit((v) => mutation.mutateAsync(v).catch(() => {}))} noValidate>
        <ErrorBox error={mutation.error} />
        <p className="muted">
          In stock: <strong>{product.stock_qty}</strong> · Reserved: <strong>{product.reserved_qty}</strong> · Available:{' '}
          <strong>{product.available_qty}</strong>
        </p>
        <div className="form-grid">
          <Field label="Type">
            <select {...register('direction')}>
              <option value="in">Add stock (received)</option>
              <option value="out">Remove stock (damaged, lost, returned)</option>
            </select>
          </Field>
          <Field label="Quantity" error={errors.quantity}>
            <input type="number" min="1" {...register('quantity')} />
          </Field>
        </div>
        <Field label="Reason" error={errors.note}>
          <input {...register('note')} placeholder="e.g. Purchase order PO-1042 received" />
        </Field>
        <p className={after < product.reserved_qty ? 'text-danger' : 'muted'}>
          Stock after change: <strong>{after}</strong>
          {after < product.reserved_qty && ` — below the ${product.reserved_qty} units reserved for pending orders`}
        </p>
      </form>
    </Modal>
  );
}

function History({ product, onClose }) {
  const [page, setPage] = useState(1);
  const { data, isLoading, error } = useQuery({
    queryKey: ['movements', product.id, page],
    queryFn: () => fetcher(`/products/${product.id}/movements`, { page, page_size: 10 }),
    placeholderData: keepPreviousData,
  });
  return (
    <Modal title={`Stock history: ${product.name}`} onClose={onClose} wide>
      {isLoading ? (
        <Spinner />
      ) : error ? (
        <ErrorBox error={error} />
      ) : data.items.length === 0 ? (
        <Empty>No stock movements yet.</Empty>
      ) : (
        <>
          <table className="table">
            <thead>
              <tr>
                <th>When</th>
                <th>Type</th>
                <th className="num">Change</th>
                <th className="num">Balance</th>
                <th>Reference / reason</th>
                <th>By</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((m) => (
                <tr key={m.id}>
                  <td className="small">{dateTime(m.created_at)}</td>
                  <td>{STATUS_LABELS[m.movement_type]}</td>
                  <td className={`num ${m.quantity_change < 0 ? 'text-danger' : 'text-success'}`}>
                    {m.quantity_change > 0 ? '+' : ''}
                    {m.quantity_change}
                  </td>
                  <td className="num">{m.balance_after}</td>
                  <td className="small">{[m.reference, m.note].filter(Boolean).join(' · ') || '—'}</td>
                  <td className="small">{m.created_by_name || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination page={page} pageSize={10} total={data.total} onChange={setPage} />
        </>
      )}
    </Modal>
  );
}

export default function Products() {
  const { hasRole } = useAuth();
  const canManage = hasRole('admin', 'manager');
  const qc = useQueryClient();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const lowStock = params.get('low_stock') === '1';
  const [search, setSearch] = useState('');
  const [showInactive, setShowInactive] = useState(false);
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState(null); // {type, product}
  const term = useDebounced(search);

  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: ['products', { term, page, lowStock, showInactive }],
    queryFn: () =>
      fetcher('/products', {
        search: term || undefined,
        page,
        page_size: PAGE_SIZE,
        low_stock: lowStock || undefined,
        active_only: !showInactive || undefined,
      }),
    placeholderData: keepPreviousData,
  });

  const remove = useMutation({
    mutationFn: (p) => api.delete(`/products/${p.id}`),
    onSuccess: ({ data: res }) => {
      qc.invalidateQueries({ queryKey: ['products'] });
      toast(res.message);
    },
    onError: (err) => toast(errorMessage(err), 'error'),
  });

  const close = () => setDialog(null);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Products & stock</h1>
          <p className="muted">Available = in stock − reserved by orders awaiting approval.</p>
        </div>
        {canManage && (
          <button className="btn btn-primary" onClick={() => setDialog({ type: 'form' })}>
            + New product
          </button>
        )}
      </div>

      <div className="toolbar">
        <input
          className="search"
          placeholder="Search by name or SKU…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
        <label className="checkbox">
          <input
            type="checkbox"
            checked={lowStock}
            onChange={(e) => {
              setParams(e.target.checked ? { low_stock: '1' } : {});
              setPage(1);
            }}
          />
          Low stock only
        </label>
        <label className="checkbox">
          <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
          Include inactive
        </label>
        {isFetching && !isLoading && <span className="spinner spinner-sm" />}
      </div>

      <div className="card card-flush">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorBox error={error} onRetry={refetch} />
        ) : data.items.length === 0 ? (
          <Empty>No products match.</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>SKU</th>
                <th>Product</th>
                <th className="num">Price</th>
                <th className="num">In stock</th>
                <th className="num">Reserved</th>
                <th className="num">Available</th>
                <th>Status</th>
                <th className="actions">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((p) => {
                const low = p.available_qty <= p.reorder_level;
                return (
                  <tr key={p.id} className={p.is_active ? '' : 'row-inactive'}>
                    <td className="mono">{p.sku}</td>
                    <td>
                      <div className="strong">{p.name}</div>
                      {p.description && <div className="muted small">{p.description}</div>}
                    </td>
                    <td className="num">{money(p.price)}</td>
                    <td className="num">{p.stock_qty}</td>
                    <td className="num">{p.reserved_qty || '—'}</td>
                    <td className={`num strong ${p.available_qty === 0 ? 'text-danger' : low ? 'text-warn' : ''}`}>
                      {p.available_qty}
                      {low && <div className="small">reorder at {p.reorder_level}</div>}
                    </td>
                    <td>{p.is_active ? <span className="badge badge-completed">Active</span> : <StatusBadge status="Inactive" />}</td>
                    <td className="actions">
                      <button className="btn btn-sm" onClick={() => setDialog({ type: 'history', product: p })}>
                        History
                      </button>
                      {canManage && (
                        <>
                          <button className="btn btn-sm" onClick={() => setDialog({ type: 'adjust', product: p })}>
                            Adjust stock
                          </button>
                          <button className="btn btn-sm" onClick={() => setDialog({ type: 'form', product: p })}>
                            Edit
                          </button>
                          {p.is_active && (
                            <button
                              className="btn btn-sm btn-danger-ghost"
                              disabled={remove.isPending}
                              onClick={() => window.confirm(`Delete or deactivate ${p.name}?`) && remove.mutate(p)}
                            >
                              Delete
                            </button>
                          )}
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}

      {dialog?.type === 'form' && <ProductForm product={dialog.product} onClose={close} />}
      {dialog?.type === 'adjust' && <AdjustStock product={dialog.product} onClose={close} />}
      {dialog?.type === 'history' && <History product={dialog.product} onClose={close} />}
    </div>
  );
}
