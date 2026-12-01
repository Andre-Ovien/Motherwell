import type { Metadata } from "next";
import "./globals.css";
import "@/styles/landing-shell.css";

export const metadata: Metadata = {
  title: { default: "MotherWell — A little space for you", template: "%s | MotherWell" },
  description: "A home for MotherWell's pregnancy and postpartum wellbeing program.",
  icons: { icon: "/brand/motherwell-emblem.png" },
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><head><link rel="preload" href="/fonts/outfit/Outfit-Variable.ttf" as="font" type="font/ttf" crossOrigin="anonymous" /></head><body><a className="skip-link" href="#main-content">Skip to content</a>{children}</body></html>;
}
