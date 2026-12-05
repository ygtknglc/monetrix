import { setLang, useLang } from "./i18n";
import { Sigma, Sparkles } from "lucide-react";
import type { ReactNode } from "react";

export const TAGLINE = "Monetary intelligence, reimagined.";

/** Says on screen whether something is produced by a model or by plain statistics. */
export function Method({ ai, children }: { ai?: boolean; children: ReactNode }) {
  return (
    <span className={ai ? "method ai" : "method"}>
      {ai ? <Sparkles size={14} aria-hidden /> : <Sigma size={14} aria-hidden />}
      {children}
    </span>
  );
}

type Head = { title: string; hint?: string; method?: ReactNode; children?: ReactNode };

export function PageHead({ title, hint, method, children }: Head) {
  return (
    <div className="page-head">
      <div>
        <div className="title">
          <h1>{title}</h1>
          {method}
        </div>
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

export function LangSwitch() {
  const lang = useLang();
  return (
    <div className="lang" role="group" aria-label="Dil / Language">
      {(["tr", "en"] as const).map((code) => (
        <button type="button" key={code} aria-pressed={lang === code} onClick={() => setLang(code)}>{code.toUpperCase()}</button>
      ))}
    </div>
  );
}

export function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 32 32" width="34" height="34" aria-hidden="true">
        <rect x=".75" y=".75" width="30.5" height="30.5" rx="9" fill="#141a2e" stroke="#d9b877" strokeWidth="1.5" />
        <path d="M8 22V11l8 8 8-8v11" fill="none" stroke="#d9b877" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="wordmark">MONETRIX</span>
    </span>
  );
}
