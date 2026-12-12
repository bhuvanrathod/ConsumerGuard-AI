/* Shared building blocks. */

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Moon, Sun } from "lucide-react";

export const DISCLAIMER =
  "ConsumerGuard AI provides educational legal information. It is not a substitute for " +
  "professional legal advice, and an answer based on your description does not establish " +
  "that any law has been broken.";

export function useTitle(title) {
  useEffect(() => { document.title = `${title} · ConsumerGuard AI`; }, [title]);
}

export function useTheme() {
  const [theme, setTheme] = useState(() => window.cgTheme.get());
  useEffect(() => {
    const update = () => setTheme(window.cgTheme.get());
    document.addEventListener("cg-theme", update);
    return () => document.removeEventListener("cg-theme", update);
  }, []);
  return [theme, window.cgTheme.set];
}

export function ThemeToggle() {
  const [theme, setTheme] = useTheme();
  const dark = theme === "dark";
  return (
    <button
      type="button" role="switch" className="theme-toggle" aria-checked={dark} aria-label="Dark theme"
      title={dark ? "Switch to light theme" : "Switch to dark theme"}
      onClick={() => setTheme(dark ? "light" : "dark")}
    >
      <Sun aria-hidden="true" className="sun" />
      <Moon aria-hidden="true" className="moon" />
      <span className="theme-knob" aria-hidden="true" />
    </button>
  );
}

export function Alert({ kind = "error", children }) {
  return <div className={`alert alert-${kind}`} role={kind === "error" ? "alert" : "note"}>{children}</div>;
}

export function Loading({ children = "Loading…" }) {
  return (
    <div className="loading" role="status">
      <span className="spinner" aria-hidden="true" />
      <span>{children}</span>
    </div>
  );
}

/* A button that opens a small panel. Closes on outside click, Escape or choice. */
export function Dropdown({ trigger, className = "", panelClass = "", children, ...buttonProps }) {
  const [open, setOpen] = useState(false);
  const holder = useRef(null);
  const close = useCallback(() => setOpen(false), []);
  useEffect(() => {
    if (!open) return undefined;
    const outside = (event) => { if (!holder.current.contains(event.target)) close(); };
    const escape = (event) => { if (event.key === "Escape") close(); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open, close]);
  return (
    <div className="dropdown" ref={holder}>
      <button type="button" className={className} aria-expanded={open} onClick={() => setOpen(!open)} {...buttonProps}>
        {trigger}
      </button>
      {open && <div className={`menu-panel ${panelClass}`}>{children(close)}</div>}
    </div>
  );
}

export function Modal({ title, onClose, wide = false, children }) {
  const dialog = useRef(null);
  const heading = useId();
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);
  return (
    <dialog
      ref={dialog} className={wide ? "dialog dialog-wide" : "dialog"} aria-labelledby={heading}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
    >
      <h2 id={heading}>{title}</h2>
      {children}
    </dialog>
  );
}

export function ConfirmDialog({ title, message, confirmLabel, danger = false, onConfirm, onCancel }) {
  return (
    <Modal title={title} onClose={onCancel}>
      <p>{message}</p>
      <div className="dialog-actions">
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button type="button" className={danger ? "btn btn-danger-solid" : "btn btn-primary"} onClick={onConfirm}>
          {confirmLabel}
        </button>
      </div>
    </Modal>
  );
}

export function PromptDialog({ title, label, initial, maxLength, confirmLabel, onConfirm, onCancel }) {
  const [value, setValue] = useState(initial);
  const [error, setError] = useState("");
  const id = useId();
  const input = useRef(null);
  useEffect(() => { input.current.select(); }, []);
  const submit = (event) => {
    event.preventDefault();
    if (!value.trim()) setError(`Enter a ${label.toLowerCase()}.`);
    else onConfirm(value.trim());
  };
  return (
    <Modal title={title} onClose={onCancel}>
      <form onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor={id}>{label}</label>
          <input id={id} ref={input} type="text" value={value} maxLength={maxLength} autoComplete="off"
            onChange={(event) => setValue(event.target.value)} />
          {error && <p className="field-error" role="alert">{error}</p>}
        </div>
        <div className="dialog-actions">
          <button type="button" className="btn" onClick={onCancel}>Cancel</button>
          <button type="submit" className="btn btn-primary">{confirmLabel}</button>
        </div>
      </form>
    </Modal>
  );
}

/* Load data for a page, with loading, error and retry states. */
export function useLoad(call) {
  const [state, setState] = useState({ loading: true });
  const latest = useRef(0);
  const callRef = useRef(call);
  callRef.current = call;
  const reload = useCallback(async () => {
    const request = ++latest.current;
    setState((value) => ({ ...value, loading: !value.data, error: "" }));
    const result = await callRef.current();
    if (request !== latest.current) return;
    setState(result.ok ? { data: result.data } : { error: result.error });
  }, []);
  useEffect(() => {
    reload();
    return () => { latest.current += 1; };
  }, [reload]);
  return { ...state, reload };
}

export function LoadState({ source, children }) {
  if (source.loading) return <Loading />;
  if (source.error) {
    return (
      <>
        <Alert>{source.error}</Alert>
        <button type="button" className="btn" onClick={source.reload}>Try again</button>
      </>
    );
  }
  return source.data === undefined ? null : children(source.data);
}

export function PageBanner({ crumb, title, lead }) {
  return (
    <div className="page-banner">
      <div className="container">
        <p className="crumb">Home <span aria-hidden="true">/</span> {crumb}</p>
        <h1>{title}</h1>
        {lead && <p className="lead">{lead}</p>}
      </div>
    </div>
  );
}
