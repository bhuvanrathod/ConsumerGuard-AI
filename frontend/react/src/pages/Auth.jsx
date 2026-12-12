/* Sign up, log in and administrator login. */

import { useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff } from "lucide-react";

import { api } from "../api.js";
import { Alert, ThemeToggle, useTitle } from "../components/ui.jsx";
import { START_TEXT, useAuth } from "../context/auth.jsx";
import { Brand } from "../layout/SiteLayout.jsx";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/* Only return to an address on this site. */
function safeNext(value) {
  return /^\/(assistant|account)(\?c=\d+)?$/.test(value || "") ? value : "/assistant";
}

function Field({ id, label, type = "text", value, onChange, error, ...rest }) {
  const [visible, setVisible] = useState(false);
  const password = type === "password";
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className={password ? "input-with-button" : undefined}>
        <input id={id} name={id} type={password && visible ? "text" : type} value={value}
          aria-invalid={Boolean(error)} aria-describedby={error ? `${id}-error` : undefined}
          onChange={(event) => onChange(event.target.value)} {...rest} />
        {password && (
          <button type="button" className="icon-button" aria-pressed={visible}
            aria-label={`Show ${label.toLowerCase()}`} onClick={() => setVisible(!visible)}>
            {visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
          </button>
        )}
      </div>
      {error && <p className="field-error" id={`${id}-error`}>{error}</p>}
    </div>
  );
}

/* Form state, validation and submission shared by the three forms. */
function useAuthForm({ initial, validate, send, done }) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useRef(null);
  const field = (name) => ({
    id: name, value: values[name], error: errors[name],
    onChange: (value) => setValues((current) => ({ ...current, [name]: value })),
  });
  const submit = async (event) => {
    event.preventDefault();
    if (busy) return;
    setProblem("");
    const found = Object.fromEntries(Object.entries(validate(values)).filter(([, message]) => message));
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first) {
      form.current.elements[first].focus();
      return;
    }
    setBusy(true);
    const result = await send(values);
    if (result.ok) await done();
    else setProblem(result.error);
    setBusy(false);
  };
  return { field, submit, problem, busy, form };
}

function SubmitButton({ busy, children }) {
  return (
    <button type="submit" className="btn btn-primary btn-large btn-block" disabled={busy}>
      {busy ? "Please wait…" : children}
    </button>
  );
}

function Split({ title, lead, children }) {
  return (
    <div className="auth-split">
      <aside className="auth-aside">
        <div>
          <h2>Know where you stand as a consumer</h2>
          <ul>
            <li><b>Structured analysis</b>Your complaint explained in plain language.</li>
            <li><b>Legal passages</b>Open and check the text behind each answer.</li>
            <li><b>Private history</b>Your conversations and follow-up questions, saved to your account.</li>
            <li><b>Complaint draft</b>Edit it and download it as a PDF or Word file.</li>
          </ul>
        </div>
      </aside>
      <section className="auth-panel">
        <div className="auth-card">
          <h1>{title}</h1>
          <p className="muted">{lead}</p>
          {children}
        </div>
      </section>
    </div>
  );
}

function AlreadyIn({ user, to, label }) {
  return (
    <div className="auth-card">
      <h1>You are logged in</h1>
      <p>Signed in as {user.email}.</p>
      <Link className="btn btn-primary btn-block" to={to}>{label}</Link>
    </div>
  );
}

export function Login() {
  useTitle("Log in");
  const { user, refresh } = useAuth();
  const [query] = useSearchParams();
  const navigate = useNavigate();
  const [submitted, setSubmitted] = useState(false);
  const { field, submit, problem, busy, form } = useAuthForm({
    initial: { email: "", password: "" },
    validate: (v) => ({
      email: EMAIL.test(v.email.trim()) ? "" : "Enter a valid email address.",
      password: v.password ? "" : "Enter your password.",
    }),
    send: (v) => api.login({ email: v.email.trim(), password: v.password }),
    done: async () => {
      setSubmitted(true);
      if (await refresh()) {
        // Text typed on the home page is waiting in the assistant.
        const waiting = sessionStorage.getItem(START_TEXT);
        navigate(waiting ? "/assistant" : safeNext(query.get("next")));
      }
    },
  });
  if (user && !submitted) return <div className="centered"><AlreadyIn user={user} to="/assistant" label="Open the assistant" /></div>;
  return (
    <Split title="Log in" lead="Access your complaints and saved conversations.">
      <form ref={form} onSubmit={submit} noValidate>
        {problem && <Alert>{problem}</Alert>}
        <Field label="Email address" type="email" autoComplete="email" autoFocus {...field("email")} />
        <Field label="Password" type="password" autoComplete="current-password" {...field("password")} />
        <SubmitButton busy={busy}>Log in</SubmitButton>
      </form>
      <div className="auth-footer">
        <p>New here? <Link to="/signup">Create an account</Link></p>
        <p><Link to="/admin/login">Administrator login</Link></p>
      </div>
    </Split>
  );
}

export function Signup() {
  useTitle("Sign up");
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const [submitted, setSubmitted] = useState(false);
  const { field, submit, problem, busy, form } = useAuthForm({
    initial: { name: "", email: "", password: "", confirm: "" },
    validate: (v) => ({
      name: v.name.trim().length >= 2 ? "" : "Enter your name (at least 2 characters).",
      email: EMAIL.test(v.email.trim()) ? "" : "Enter a valid email address.",
      password: v.password.length >= 6 ? "" : "Use a password of at least 6 characters.",
      confirm: v.confirm === v.password ? "" : "The passwords do not match.",
    }),
    send: (v) => api.register({ email: v.email.trim(), username: v.name.trim(), password: v.password }),
    done: async () => {
      setSubmitted(true);
      if (await refresh()) navigate("/assistant");
    },
  });
  if (user && !submitted) return <div className="centered"><AlreadyIn user={user} to="/assistant" label="Open the assistant" /></div>;
  return (
    <Split title="Sign up" lead="Create an account to analyse complaints and keep your history private.">
      <form ref={form} onSubmit={submit} noValidate>
        {problem && <Alert>{problem}</Alert>}
        <Field label="Full name" autoComplete="name" maxLength="100" autoFocus {...field("name")} />
        <Field label="Email address" type="email" autoComplete="email" {...field("email")} />
        <Field label="Password" type="password" autoComplete="new-password" {...field("password")} />
        <p className="hint">Use at least 6 characters.</p>
        <Field label="Confirm password" type="password" autoComplete="new-password" {...field("confirm")} />
        <SubmitButton busy={busy}>Create account</SubmitButton>
      </form>
      <div className="auth-footer"><p>Already have an account? <Link to="/login">Log in</Link></p></div>
    </Split>
  );
}

export function AdminLogin() {
  useTitle("Administrator login");
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const { field, submit, problem, busy, form } = useAuthForm({
    initial: { email: "", password: "" },
    validate: (v) => ({
      email: EMAIL.test(v.email.trim()) ? "" : "Enter a valid email address.",
      password: v.password ? "" : "Enter your password.",
    }),
    send: (v) => api.adminLogin({ email: v.email.trim(), password: v.password }),
    done: async () => { if (await refresh()) navigate("/admin"); },
  });
  return (
    <div className="admin-login">
      <header className="admin-login-bar">
        <Link to="/" className="back-link"><ArrowLeft aria-hidden="true" /> Back to website</Link>
        <ThemeToggle />
      </header>
      <main id="main" tabIndex={-1}>
        <div className="view">
          {user?.is_admin ? <AlreadyIn user={user} to="/admin" label="Open the dashboard" /> : (
            <div className="auth-card">
              <Brand suffix="Admin" />
              <h1>Administrator login</h1>
              <p className="muted">For people who manage the knowledge base.</p>
              {user && <Alert kind="info">You are signed in as {user.email}, which is not an administrator account.</Alert>}
              <form ref={form} onSubmit={submit} noValidate>
                {problem && <Alert>{problem}</Alert>}
                <Field label="Administrator email" type="email" autoComplete="email" autoFocus {...field("email")} />
                <Field label="Password" type="password" autoComplete="current-password" {...field("password")} />
                <SubmitButton busy={busy}>Log in to dashboard</SubmitButton>
              </form>
              <div className="auth-footer"><p><Link to="/login">Back to user login</Link></p></div>
            </div>
          )}
        </div>
      </main>
      <footer className="admin-login-foot">© {new Date().getFullYear()} ConsumerGuard AI · Authorised administrators only</footer>
    </div>
  );
}
