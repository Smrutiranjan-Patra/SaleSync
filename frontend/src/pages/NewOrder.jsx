import { useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useFieldArray, useForm, useWatch } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { api, fetcher } from '../api/client';
import { ErrorBox, Field, Spinner, useToast } from '../components/ui';
import { money } from '../format';

const schema = z.object({
  customer_id: z.coerce.number({ message: 'Choose a customer' }).int().positive('Choose a customer'),
  notes: z.string().trim().max(500, 'At most 500 characters'),
  items: z
    .array(
      z.object({
        product_id: z.coerce.number().int().positive('Choose a product'),
        quantity: z.coerce.number({ message: 'Enter a quantity' }).int('Whole numbers only').min(1, 'At least 1').max(100000),
      }),
    )
    .min(1, 'Add at least one product')
    .refine((items) => new Set(items.map((i) => i.product_id)).size === items.length, {
      message: 'Each product can only appear once — combine the quantities',
    }),
});

export default function NewOrder() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();

  const customers = useQuery({
    queryKey: ['customers', 'active-all'],
    queryFn: () => fetcher('/customers', { active_only: true, page_size: 100 }),
  });
  const products = useQuery({
    queryKey: ['products', 'active-all'],
    queryFn: () => fetcher('/products', { active_only: true, page_size: 100 }),
    staleTime: 0,
  });
  const config = useQuery({ queryKey: ['config'], queryFn: () => fetcher('/config'), staleTime: Infinity });

  const {
    register,
    control,
    handleSubmit,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { customer_id: '', notes: '', items: [{ product_id: '', quantity: 1 }] },
  });
  const { fields, append, remove } = useFieldArray({ control, name: 'items' });
  const items = useWatch({ control, name: 'items' });

  const byId = useMemo(() => Object.fromEntries((products.data?.items || []).map((p) => [p.id, p])), [products.data]);

  const lines = (items || []).map((it) => {
    const product = byId[Number(it.product_id)];
    const qty = Number(it.quantity) || 0;
    return {
      product,
      qty,
      total: product ? product.price * qty : 0,
      short: product ? qty > product.available_qty : false,
    };
  });
  const total = lines.reduce((sum, l) => sum + l.total, 0);
  const threshold = config.data?.approval_threshold;
  const needsApproval = threshold !== undefined && total > threshold;
  const anyShort = lines.some((l) => l.short);

  const mutation = useMutation({
    mutationFn: (values) =>
      api.post('/orders', {
        customer_id: values.customer_id,
        notes: values.notes || null,
        items: values.items.map((i) => ({ product_id: i.product_id, quantity: i.quantity })),
      }),
    onSuccess: ({ data }) => {
      ['orders', 'products', 'dashboard', 'approvals'].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      toast(
        data.status === 'COMPLETED'
          ? `Order ${data.order_number} completed and stock updated`
          : `Order ${data.order_number} sent for manager approval`,
      );
      navigate(`/orders/${data.id}`);
    },
    onError: () => products.refetch(), // stock may have changed underneath us
  });

  if (customers.isLoading || products.isLoading) return <Spinner />;
  if (customers.error || products.error)
    return <ErrorBox error={customers.error || products.error} onRetry={() => (customers.refetch(), products.refetch())} />;

  return (
    <div className="page page-narrow">
      <div className="page-header">
        <div>
          <Link to="/orders" className="back-link">
            ← Orders
          </Link>
          <h1>New sales order</h1>
        </div>
      </div>

      <form onSubmit={handleSubmit((v) => mutation.mutateAsync(v).catch(() => {}))} noValidate>
        <ErrorBox error={mutation.error} />

        <section className="card">
          <h2>Customer</h2>
          <Field label="Customer" error={errors.customer_id}>
            <select {...register('customer_id')}>
              <option value="">Select a customer…</option>
              {customers.data.items.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                  {c.email ? ` — ${c.email}` : ''}
                </option>
              ))}
            </select>
          </Field>
          {customers.data.items.length === 0 && (
            <p className="muted">
              No active customers. <Link to="/customers">Add one first.</Link>
            </p>
          )}
        </section>

        <section className="card">
          <h2>Products</h2>
          <table className="table order-lines">
            <thead>
              <tr>
                <th>Product</th>
                <th className="num">Unit price</th>
                <th className="num">Available</th>
                <th className="num qty-col">Quantity</th>
                <th className="num">Line total</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {fields.map((field, index) => {
                const line = lines[index] || {};
                const err = errors.items?.[index];
                return (
                  <tr key={field.id}>
                    <td>
                      <select {...register(`items.${index}.product_id`)} aria-label="Product">
                        <option value="">Select a product…</option>
                        {products.data.items.map((p) => (
                          <option key={p.id} value={p.id} disabled={p.available_qty === 0}>
                            {p.sku} — {p.name}
                            {p.available_qty === 0 ? ' (out of stock)' : ''}
                          </option>
                        ))}
                      </select>
                      {err?.product_id && <div className="field-error">{err.product_id.message}</div>}
                    </td>
                    <td className="num">{line.product ? money(line.product.price) : '—'}</td>
                    <td className="num">{line.product ? line.product.available_qty : '—'}</td>
                    <td className="num qty-col">
                      <input
                        type="number"
                        min="1"
                        className={line.short || err?.quantity ? 'input-error' : ''}
                        aria-label="Quantity"
                        {...register(`items.${index}.quantity`)}
                      />
                      {err?.quantity && <div className="field-error">{err.quantity.message}</div>}
                      {line.short && <div className="field-error">Only {line.product.available_qty} available</div>}
                    </td>
                    <td className="num strong">{line.product ? money(line.total) : '—'}</td>
                    <td>
                      <button
                        type="button"
                        className="icon-btn"
                        onClick={() => remove(index)}
                        disabled={fields.length === 1}
                        aria-label="Remove line"
                      >
                        ×
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {errors.items?.root && <div className="field-error">{errors.items.root.message}</div>}
          {errors.items?.message && <div className="field-error">{errors.items.message}</div>}
          <button type="button" className="btn btn-sm" onClick={() => append({ product_id: '', quantity: 1 })}>
            + Add product
          </button>

          <div className="order-total">
            <span>Order total</span>
            <strong>{money(total)}</strong>
          </div>
          {needsApproval && (
            <div className="alert alert-warn">
              This order is above the approval limit of {money(threshold)}. It will be sent to a manager for approval and
              the stock will be reserved until they decide.
            </div>
          )}
        </section>

        <section className="card">
          <Field label="Notes (optional)" error={errors.notes}>
            <textarea rows={2} {...register('notes')} placeholder="Delivery instructions, PO number…" />
          </Field>
        </section>

        <div className="form-actions">
          <Link to="/orders" className="btn">
            Cancel
          </Link>
          <button className="btn btn-primary" disabled={mutation.isPending || anyShort}>
            {mutation.isPending ? 'Placing order…' : needsApproval ? 'Submit for approval' : 'Place order'}
          </button>
        </div>
      </form>
    </div>
  );
}
