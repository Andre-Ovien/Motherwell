import Link from "next/link";
import { appStoreLinks } from "@/lib/navigation/routes";
import { Brand } from "./brand";

export function SiteFooter() {
  return (
    <footer className="site-footer container">
      <div className="footer-top">
        <div><Brand /><p>A little space for you.<br />Through pregnancy and beyond.</p></div>
        <nav aria-label="Footer navigation">
          <Link href="/program">The program</Link>
          <Link href="/about">About MotherWell</Link>
          {appStoreLinks.map(({ label, href }) => <Link key={href} href={href}>{label}</Link>)}
        </nav>
      </div>
      <div className="footer-bottom"><span>© {new Date().getFullYear()} MotherWell</span></div>
    </footer>
  );
}
