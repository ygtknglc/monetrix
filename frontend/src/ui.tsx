import type { ReactNode } from "react";

export function PageHead({ title, hint, children }: { title: string; hint?: string; children?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {hint && <p className="muted">{hint}</p>}
      </div>
      {children && <div className="toolbar">{children}</div>}
    </div>
  );
}

export function Empty({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  return (
    <div className="card empty">
      <span className="icon-tile">{icon}</span>
      <p>{children}</p>
    </div>
  );
}

export function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
        <rect width="32" height="32" rx="9" fill="#34d399" />
        <path d="M7 21l6-7 5 4 7-9" fill="none" stroke="#06221f" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      Finans Zekâsı
    </span>
  );
}
