import {
  useEffect,
  useId,
  useRef,
  type ReactNode,
  type ButtonHTMLAttributes,
} from "react";
import { Link, useLocation } from "react-router-dom";
import { statusText, type Integration } from "../config/capabilities";
import { errorMessage } from "../services/api";
import type { Evidence } from "../services/contracts";

const paths: Record<string, ReactNode> = {
  grid: (
    <>
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </>
  ),
  spark: (
    <>
      <path d="m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3Z" />
      <path d="M20 2v4M18 4h4" />
    </>
  ),
  shield: (
    <>
      <path d="m12 3 8 3v6c0 4-5 8-8 9-3-1-8-5-8-9V6Z" />
      <path d="m8 12 3 3 5-6" />
    </>
  ),
  chart: (
    <>
      <path d="M4 3v17h17M7 15l4-5 4 2 6-7" />
      <path d="M18 5h3v3" />
    </>
  ),
  layers: (
    <>
      <path d="m12 3 10 5-10 5L2 8Zm-9 9 9 5 9-5M3 16l9 5 9-5" />
    </>
  ),
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  compare: (
    <>
      <path d="M8 3v18M16 3v18M3 7h5M16 17h5" />
      <circle cx="8" cy="7" r="3" />
      <circle cx="16" cy="17" r="3" />
    </>
  ),
  activity: <path d="M2 12h5l3-8 4 16 3-8h5" />,
  search: (
    <>
      <circle cx="10.5" cy="10.5" r="6.5" />
      <path d="m16 16 5 5" />
    </>
  ),
  settings: (
    <>
      <path d="m9 3-1 3-3 1v3l-2 2 2 2v3l3 1 1 3h6l1-3 3-1v-3l2-2-2-2V7l-3-1-1-3Z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  user: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21v-3c0-5 16-5 16 0v3" />
    </>
  ),
  sun: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2" />
    </>
  ),
  moon: <path d="M20 15a9 9 0 0 1-11-11A9 9 0 1 0 20 15Z" />,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  close: <path d="m6 6 12 12M6 18 18 6" />,
  check: <path d="m5 12 4 4L19 6" />,
  chevron: <path d="m9 5 7 7-7 7" />,
  down: <path d="m6 9 6 6 6-6" />,
  external: (
    <>
      <path d="M14 3h7v7m-1-6L10 14M10 3H4v17h17v-6" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v6m0-10v1" />
    </>
  ),
  logout: (
    <>
      <path d="M9 3H4v18h5M9 12h12m-4-4 4 4-4 4" />
    </>
  ),
  eye: (
    <>
      <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  lock: (
    <>
      <rect x="5" y="10" width="14" height="11" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </>
  ),
  book: (
    <>
      <path d="M12 5c-3-3-7-3-10-2v16c4-1 7 0 10 2 3-2 6-3 10-2V3c-3-1-7-1-10 2Zm0 0v16" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
};
export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name] || paths.info}
    </svg>
  );
}
export function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
}) {
  return (
    <button className={`button ${variant} ${className}`} {...props}>
      {children}
    </button>
  );
}
export function AppLink({
  to,
  children,
  className = "",
}: {
  to: string;
  children: ReactNode;
  className?: string;
}) {
  const { search } = useLocation();
  const demo = new URLSearchParams(search).get("mode") === "demo";
  return (
    <Link className={className} to={workspaceHref(to, demo)}>
      {children}
    </Link>
  );
}
export function workspaceHref(to: string, demo: boolean) {
  const url = new URL(to, window.location.origin);
  if (
    demo &&
    (url.pathname.startsWith("/app") ||
      ["/profile", "/onboarding"].includes(url.pathname))
  )
    url.searchParams.set("mode", "demo");
  return url.pathname + url.search + url.hash;
}
export function Status({ state }: { state: Integration }) {
  return (
    <span className={`status ${state}`}>
      <span aria-hidden="true" className="status-mark" />
      {statusText[state]}
    </span>
  );
}
export function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <section className={`panel ${className}`}>{children}</section>;
}
export function PageHeading({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <header className="page-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      {children && <div className="heading-actions">{children}</div>}
    </header>
  );
}
export function EmptyState({
  icon = "layers",
  title,
  children,
  action,
}: {
  icon?: string;
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <span className="empty-icon">
        <Icon name={icon} size={26} />
      </span>
      <h3>{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  );
}
export function ErrorState({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  return (
    <div className="error-state" role="alert">
      <Icon name="info" />
      <div>
        <strong>Unavailable / Error</strong>
        <p>{errorMessage(error)}</p>
        {retry && (
          <Button variant="secondary" onClick={retry}>
            Try again
          </Button>
        )}
      </div>
    </div>
  );
}
export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="skeleton-wrap" role="status" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="skeleton" />
      ))}
    </div>
  );
}
export function DemoBanner({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`demo-banner ${compact ? "compact" : ""}`}>
      <Icon name="eye" />
      <div>
        <strong>Demo / Mock mode</strong>
        <span>
          Synthetic presentation data · no live research, verdicts or spending
        </span>
      </div>
    </div>
  );
}
export function NotIntegrated({
  dependency,
  step,
  onPreview,
}: {
  dependency: string;
  step: number;
  onPreview?: () => void;
}) {
  return (
    <div className="integration-note">
      <span className="empty-icon">
        <Icon name="lock" />
      </span>
      <div>
        <Status state="not_integrated" />
        <h3>Designed for what’s next.</h3>
        <p>
          {dependency} will connect in Step {step}. This screen is ready to
          preview; it cannot produce a live result yet.
        </p>
        {onPreview && (
          <Button variant="secondary" onClick={onPreview}>
            <Icon name="eye" />
            Open labeled demo
          </Button>
        )}
      </div>
    </div>
  );
}
export function Dialog({
  title,
  children,
  onClose,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const titleId = useId();
  useEffect(() => {
    const element = ref.current!;
    if (!opener.current && document.activeElement instanceof HTMLElement)
      opener.current = document.activeElement;
    if (!element.open) element.showModal();
    return () => {
      element.close();
      if (opener.current?.isConnected)
        opener.current.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      className={`dialog ${wide ? "wide" : ""}`}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="dialog-heading">
        <h2 id={titleId}>{title}</h2>
        <Button variant="ghost" aria-label="Close dialog" onClick={onClose}>
          <Icon name="close" />
        </Button>
      </div>
      {children}
    </dialog>
  );
}
export function EvidenceCard({
  item,
  onOpen,
}: {
  item: Evidence;
  onOpen?: () => void;
}) {
  return (
    <article className="evidence-card">
      <div className="row between">
        <span className="source-label">
          <Icon name="layers" size={16} />
          {item.source}
        </span>
        {item.synthetic && <Status state="demo" />}
      </div>
      <blockquote>{item.quote}</blockquote>
      <div className="row between">
        <code>{item.evidence_id}</code>
        {onOpen ? (
          <Button variant="ghost" onClick={onOpen}>
            Details
          </Button>
        ) : (
          <a href={item.url} target="_blank" rel="noopener noreferrer">
            Open source <Icon name="external" size={14} />
          </a>
        )}
      </div>
      <p className="metadata">Retrieved {formatDate(item.retrieved_at)}</p>
    </article>
  );
}
export function Metric({
  label,
  value,
  detail,
  icon,
}: {
  label: string;
  value: ReactNode;
  detail: string;
  icon: string;
}) {
  return (
    <Panel className="metric">
      <div className="row between">
        <span>{label}</span>
        <Icon name={icon} />
      </div>
      <strong>{value}</strong>
      <p>{detail}</p>
    </Panel>
  );
}
export const formatDate = (value: string) =>
  new Intl.DateTimeFormat("en", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
