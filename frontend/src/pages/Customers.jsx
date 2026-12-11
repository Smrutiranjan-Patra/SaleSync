import { useState } from 'react';
import { Link } from 'react-router-dom';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { api, errorMessage, fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Empty, ErrorBox, Field, Modal, Pagination, Spinner, StatusBadge, useDebounced, useToast } from '../components/ui';

const PAGE_SIZE = 15;

const customerSchema = z.object({
  name: z.string().trim().min(2, 'At least 2 characters').max(150),
  email: z.union([z.literal(''), z.string().trim().email('Enter a valid email')]),
  phone: z.union([z.literal(''), z.string().trim().regex(/^[0-9+\-() ]{6,30}$/, 'Digits, spaces, + - ( ) only')]),
  address: z.string().trim().max(2000),
  is_active: z.boolean(),
});

function CustomerForm({ customer, onClose }) {
  const isEdit = Boolean(customer);
  const qc = useQueryClient();
  const toast = useToast();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(customerSchema),
    defaultValues: {
      name: customer?.name ?? '',
      email: customer?.email ?? '',
      phone: customer?.phone ?? '',
      address: customer?.address ?? '',
      is_active: customer?.is_active ?? true,
    },
  });
  const mutation = useMutation({
    mutationFn: ({ is_active, ...values }) =>
      isEdit ? api.patch(`/customers/${customer.id}`, { ...values, is_active }) : api.post('/customers', values),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['customers'] });
      toast(isEdit ? 'Customer updated' : 'Customer created');
      onClose();
    },
  });

  return (
    <Modal
      title={isEdit ? `Edit ${customer.name}` : 'New customer'}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" form="customer-form" disabled={mutation.isPending}>
            {mutation.isPending ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <form id="customer-form" onSubmit={handleSubmit((v) => mutation.mutateAsync(v).catch(() => {}))} noValidate>
        <ErrorBox error={mutation.error} />
        <Field label="Name" error={errors.name}>
          <input {...register('name')} autoFocus />
        </Field>
        <div className="form-grid">
          <Field label="Email" error={errors.email}>
            <input type="email" {...register('email')} />
          </Field>
          <Field label="Phone" error={errors.phone}>
            <input {...register('phone')} />
          </Field>
        </div>
        <Field label="Address" error={errors.address}>
          <textarea rows={2} {...register('address')} />
        </Field>
        {isEdit && (
          <label className="checkbox">
            <input type="checkbox" {...register('is_active')} /> Active (can receive new orders)
          </label>
        )}
      </form>
    </Modal>
  );
}

export default function Customers() {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null); // null | {} (new) | customer
  const term = useDebounced(search);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['customers', { term, page }],
    queryFn: () => fetcher('/customers', { search: term || undefined, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const remove = useMutation({
    mutationFn: (c) => api.delete(`/customers/${c.id}`),
    onSuccess: ({ data: res }) => {
      qc.invalidateQueries({ queryKey: ['customers'] });
      toast(res.message);
    },
    onError: (err) => toast(errorMessage(err), 'error'),
  });

  return (
    <div className="page">
      <div className="page-header">
        <h1>Customers</h1>
        <button className="btn btn-primary" onClick={() => setEditing({})}>
          + New customer
        </button>
      </div>

      <div className="toolbar">
        <input
          className="search"
          placeholder="Search by name, email or phone…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
      </div>

      <div className="card card-flush">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorBox error={error} onRetry={refetch} />
        ) : data.items.length === 0 ? (
          <Empty>No customers match.</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Contact</th>
                <th>Address</th>
                <th>Status</th>
                <th className="actions">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((c) => (
                <tr key={c.id} className={c.is_active ? '' : 'row-inactive'}>
                  <td className="strong">{c.name}</td>
                  <td>
                    <div>{c.email || '—'}</div>
                    <div className="muted small">{c.phone}</div>
                  </td>
                  <td className="small">{c.address || '—'}</td>
                  <td>{c.is_active ? <span className="badge badge-completed">Active</span> : <StatusBadge status="Inactive" />}</td>
                  <td className="actions">
                    <Link className="btn btn-sm" to={`/orders?customer_id=${c.id}`}>
                      Orders
                    </Link>
                    <button className="btn btn-sm" onClick={() => setEditing(c)}>
                      Edit
                    </button>
                    {hasRole('admin', 'manager') && c.is_active && (
                      <button
                        className="btn btn-sm btn-danger-ghost"
                        onClick={() => window.confirm(`Delete or deactivate ${c.name}?`) && remove.mutate(c)}
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}

      {editing && <CustomerForm customer={editing.id ? editing : null} onClose={() => setEditing(null)} />}
    </div>
  );
}
