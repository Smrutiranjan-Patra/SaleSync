import { useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { api, fetcher } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Empty, ErrorBox, Field, Modal, Pagination, Spinner, StatusBadge, useToast } from '../components/ui';
import { dateTime, ROLE_LABELS } from '../format';

const PAGE_SIZE = 20;

const createSchema = z.object({
  full_name: z.string().trim().min(2, 'At least 2 characters').max(120),
  email: z.string().trim().email('Enter a valid email'),
  role: z.enum(['admin', 'manager', 'sales']),
  password: z.string().min(8, 'At least 8 characters'),
  is_active: z.boolean(),
});
const editSchema = createSchema.extend({
  password: z.union([z.literal(''), z.string().min(8, 'At least 8 characters')]),
});

function UserForm({ editUser, onClose }) {
  const isEdit = Boolean(editUser);
  const { user: me } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(isEdit ? editSchema : createSchema),
    defaultValues: {
      full_name: editUser?.full_name ?? '',
      email: editUser?.email ?? '',
      role: editUser?.role ?? 'sales',
      password: '',
      is_active: editUser?.is_active ?? true,
    },
  });
  const mutation = useMutation({
    mutationFn: ({ email, password, ...rest }) =>
      isEdit
        ? api.patch(`/users/${editUser.id}`, { ...rest, ...(password ? { password } : {}) })
        : api.post('/users', { email, password, full_name: rest.full_name, role: rest.role }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['users'] });
      toast(isEdit ? 'User updated' : 'User created');
      onClose();
    },
  });
  const self = isEdit && editUser.id === me.id;

  return (
    <Modal
      title={isEdit ? `Edit ${editUser.full_name}` : 'New user'}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" form="user-form" disabled={mutation.isPending}>
            {mutation.isPending ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <form id="user-form" onSubmit={handleSubmit((v) => mutation.mutateAsync(v).catch(() => {}))} noValidate>
        <ErrorBox error={mutation.error} />
        <Field label="Full name" error={errors.full_name}>
          <input {...register('full_name')} />
        </Field>
        <Field label="Email" error={errors.email}>
          <input type="email" {...register('email')} readOnly={isEdit} />
        </Field>
        <div className="form-grid">
          <Field label="Role" error={errors.role}>
            {self ? (
              <>
                <input type="hidden" {...register('role')} />
                <input value="Admin (you cannot change your own role)" readOnly />
              </>
            ) : (
              <select {...register('role')}>
                <option value="sales">Sales — creates orders</option>
                <option value="manager">Manager — approves orders, manages stock</option>
                <option value="admin">Admin — everything, including users</option>
              </select>
            )}
          </Field>
          <Field label={isEdit ? 'New password (optional)' : 'Password'} error={errors.password}>
            <input type="password" autoComplete="new-password" {...register('password')} />
          </Field>
        </div>
        {isEdit && !self && (
          <label className="checkbox">
            <input type="checkbox" {...register('is_active')} /> Active (can sign in)
          </label>
        )}
      </form>
    </Modal>
  );
}

export default function Users() {
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null);
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['users', page],
    queryFn: () => fetcher('/users', { page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  return (
    <div className="page">
      <div className="page-header">
        <h1>Users</h1>
        <button className="btn btn-primary" onClick={() => setEditing({})}>
          + New user
        </button>
      </div>
      <div className="card card-flush">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorBox error={error} onRetry={refetch} />
        ) : data.items.length === 0 ? (
          <Empty>No users.</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Status</th>
                <th>Created</th>
                <th className="actions" />
              </tr>
            </thead>
            <tbody>
              {data.items.map((u) => (
                <tr key={u.id} className={u.is_active ? '' : 'row-inactive'}>
                  <td className="strong">{u.full_name}</td>
                  <td>{u.email}</td>
                  <td>
                    <span className={`role role-${u.role}`}>{ROLE_LABELS[u.role]}</span>
                  </td>
                  <td>{u.is_active ? <span className="badge badge-completed">Active</span> : <StatusBadge status="Inactive" />}</td>
                  <td className="small muted">{dateTime(u.created_at)}</td>
                  <td className="actions">
                    <button className="btn btn-sm" onClick={() => setEditing(u)}>
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}
      {editing && <UserForm editUser={editing.id ? editing : null} onClose={() => setEditing(null)} />}
    </div>
  );
}
