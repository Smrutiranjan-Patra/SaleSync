import { useEffect, useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useAuth } from '../auth/AuthContext';
import { ErrorBox, Field } from '../components/ui';

const schema = z.object({
  email: z.string().trim().min(1, 'Email is required').email('Enter a valid email'),
  password: z.string().min(1, 'Password is required'),
});

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema), defaultValues: { email: '', password: '' } });

  // Free hosting puts the API to sleep when idle; explain a slow first sign-in.
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!isSubmitting) return setSlow(false);
    const t = setTimeout(() => setSlow(true), 5000);
    return () => clearTimeout(t);
  }, [isSubmitting]);

  if (user) return <Navigate to={location.state?.from?.pathname || '/'} replace />;

  const onSubmit = async ({ email, password }) => {
    setError(null);
    try {
      await login(email, password);
      navigate(location.state?.from?.pathname || '/', { replace: true });
    } catch (err) {
      setError(err);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="brand brand-light">
          <span className="brand-mark">▲</span>
          <div>
            <div className="brand-name">SaleSync</div>
            <div className="brand-sub">Sign in to continue</div>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} noValidate>
          <ErrorBox error={error} />
          <Field label="Email" error={errors.email}>
            <input type="email" autoComplete="username" autoFocus {...register('email')} />
          </Field>
          <Field label="Password" error={errors.password}>
            <input type="password" autoComplete="current-password" {...register('password')} />
          </Field>
          <button className="btn btn-primary btn-block" disabled={isSubmitting}>
            {isSubmitting ? 'Signing in…' : 'Sign in'}
          </button>
          {slow && (
            <p className="muted small slow-hint">
              The server is waking up after being idle. This can take up to a minute the first time.
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
