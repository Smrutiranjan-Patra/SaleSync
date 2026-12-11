import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import { ErrorBox, Field, Modal, useToast } from './ui';
import { money } from '../format';

/** Approve or reject an order awaiting approval. A reason is required to reject. */
export default function DecisionModal({ order, action, onClose }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [comment, setComment] = useState('');
  const [touched, setTouched] = useState(false);
  const approving = action === 'approve';
  const invalid = !approving && comment.trim().length < 3;

  const mutation = useMutation({
    mutationFn: () => api.post(`/approvals/${order.id}/${action}`, { comment: comment.trim() || null }),
    onSuccess: ({ data }) => {
      ['orders', 'order', 'approvals', 'products', 'dashboard', 'emails'].forEach((k) =>
        qc.invalidateQueries({ queryKey: [k] }),
      );
      toast(`Order ${data.order_number} ${approving ? 'approved' : 'rejected'}. ${data.created_by_name} will be emailed.`);
      onClose();
    },
  });

  const submit = (e) => {
    e.preventDefault();
    setTouched(true);
    if (!invalid) mutation.mutate();
  };

  return (
    <Modal
      title={`${approving ? 'Approve' : 'Reject'} ${order.order_number}`}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button
            className={`btn ${approving ? 'btn-success' : 'btn-danger'}`}
            form="decision-form"
            disabled={mutation.isPending}
          >
            {mutation.isPending ? 'Saving…' : approving ? 'Approve order' : 'Reject order'}
          </button>
        </>
      }
    >
      <form id="decision-form" onSubmit={submit} noValidate>
        <ErrorBox error={mutation.error} />
        <p>
          <strong>{order.customer_name}</strong> · {money(order.total_amount)} · requested by {order.created_by_name}
        </p>
        <p className="muted small">
          {approving
            ? 'Approving deducts the reserved stock and completes the order.'
            : 'Rejecting releases the reserved stock back to inventory.'}
        </p>
        <Field
          label={approving ? 'Comment (optional)' : 'Reason for rejection'}
          error={touched && invalid ? 'Give a reason (at least 3 characters)' : null}
        >
          <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={500} autoFocus />
        </Field>
      </form>
    </Modal>
  );
}
