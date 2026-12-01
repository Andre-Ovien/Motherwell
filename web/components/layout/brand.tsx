import Link from "next/link";

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link className={`brand${compact ? " brand--compact" : ""}`} href="/" aria-label="Matercove home">
      <img src="/brand/matercove-emblem.png" width="42" height="42" alt="" />
      <span>Matercove<span className="brand-dot">.</span></span>
    </Link>
  );
}
