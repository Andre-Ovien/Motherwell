import { appStoreLinks } from "@/lib/navigation/routes";

const quickLinks = [
  { label: "Made for you", href: "/#support" },
  { label: "Every chapter", href: "/#how-it-works" },
  { label: "Your questions", href: "/#faq" },
  { label: "Program information", href: "/program" },
  { label: "About MotherWell", href: "/about" },
  ...appStoreLinks,
];

export function LandingFooter({ topHref = "#home" }: { topHref?: string }) {
  return (
    <footer className="mw-footer" id="footer" aria-labelledby="mw-footer-title">
      <img className="mw-footer-ribbon" src="/brand/website/ribbon-knot-v1.png" alt="" loading="lazy" width="156" height="156" />
      <div className="mw-footer-contours" aria-hidden="true"><i /><i /><i /><i /></div>
      <div className="mw-footer-brand">
        <p className="mw-footer-kicker">A LITTLE SPACE FOR YOU</p>
        <h2 id="mw-footer-title">MotherWell<span>.</span></h2>
        <p>Your chapter. Your kind of care.</p>
        <a className="mw-footer-cta" href="/#support">Discover your support</a>
      </div>
      <div className="mw-footer-bottom-grid">
        <div className="mw-footer-intro"><p>Motherhood makes room<br />for so much. Make room for you.</p><span>Wellbeing, care and connection.<br />Through pregnancy and beyond.</span></div>
        <nav className="mw-footer-nav" aria-label="Footer navigation"><h3 className="mw-footer-links-title">Useful links</h3>{quickLinks.map(({ label, href }) => <a key={href} href={href}>{label}</a>)}</nav>
      </div>
      <div className="mw-footer-legal"><span>© {new Date().getFullYear()} MotherWell</span><span>Pregnancy · Postpartum · Wellbeing</span><a href={topHref}>Back to top</a></div>
    </footer>
  );
}
