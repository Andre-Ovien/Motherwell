"use client";

import { useState } from "react";
import { Menu, X } from "lucide-react";

const links = [
  { href: "#support", label: "Made for you" },
  { href: "#how-it-works", label: "Every chapter" },
  { href: "#faq", label: "FAQs" },
];

export function LandingHeader() {
  const [open, setOpen] = useState(false);
  return (
    <header className="mw-header">
      <a className="mw-wordmark" href="#home" aria-label="MotherWell home" onClick={() => setOpen(false)}>
        <img src="/brand/motherwell-emblem.png" alt="" width="38" height="38" />
        <span>MotherWell<span className="mw-wordmark-dot">.</span></span>
      </a>
      <nav className="mw-header-links" aria-label="Main navigation">
        {links.map((link) => <a key={link.href} href={link.href}>{link.label}</a>)}
      </nav>
      <a className="mw-header-cta" href="#support">Find your space</a>
      <button className="mw-menu-toggle" type="button" aria-label={open ? "Close navigation" : "Open navigation"} aria-expanded={open} aria-controls="mw-mobile-menu" onClick={() => setOpen(!open)}>
        {open ? <X aria-hidden="true" size={23} /> : <Menu aria-hidden="true" size={23} />}
      </button>
      {open && <nav id="mw-mobile-menu" className="mw-mobile-menu" aria-label="Mobile navigation">
        {links.map((link) => <a key={link.href} href={link.href} onClick={() => setOpen(false)}>{link.label}</a>)}
        <a href="#support" onClick={() => setOpen(false)}>Find your space</a>
      </nav>}
    </header>
  );
}
