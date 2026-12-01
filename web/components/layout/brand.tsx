import Link from "next/link";

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link className={`brand${compact ? " brand--compact" : ""}`} href="/" aria-label="MotherWell home">
      <img src="/brand/motherwell-emblem.png" width="42" height="42" alt="" />
      <span>MotherWell<span className="brand-dot">.</span></span>
    </Link>
  );
}
