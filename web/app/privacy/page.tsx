import type { Metadata } from "next";
import Link from "next/link";
import { LandingFooter } from "@/components/landing/landing-footer";
import { SiteLayout } from "@/components/layout/site-layout";
import { PageIntro } from "@/components/sections/page-intro";
import { privacyEmail } from "@/lib/public-contact";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: "How MotherWell handles information from the website and member app.",
};

export default function PrivacyPage() {
  const email = privacyEmail();
  const organization = process.env.MOTHERWELL_LEGAL_NAME?.trim();

  return (
    <SiteLayout footer={<LandingFooter topHref="#main-content" />}>
      <PageIntro eyebrow="Draft for review" title="Privacy Policy">
        <p>This policy describes how {organization ?? "MotherWell"} handles information from the member app and public website.</p>
      </PageIntro>
      <article className="container policy-content">
        <section>
          <h2>Information we collect</h2>
          <ul>
            <li><strong>Account and profile.</strong> Your name, email address, sign-in and verification information, and the profile details or photo you provide.</li>
            <li><strong>Program and wellness information.</strong> Information you share about pregnancy or postpartum care, consent and enrollment records, check-ins, and concerns.</li>
            <li><strong>Communications and Community.</strong> Care messages, requests for a call, posts, replies, photos, reports, and participation in Spaces and video sessions. Calls or sessions may be recorded when recording is enabled and disclosed.</li>
            <li><strong>Device and security information.</strong> Session, device, notification, and security records used to keep accounts and services working.</li>
          </ul>
          <p>We receive this information from your account activity, the details you enter or share, and records created as you use the service.</p>
        </section>
        <section>
          <h2>How we use information</h2>
          <p>We use it to manage accounts, provide program and care features, deliver messages and notifications, operate Community, address safety reports, troubleshoot problems, and protect accounts.</p>
        </section>
        <section>
          <h2>Who can access information</h2>
          <p>Authorized staff and assigned care providers access information according to their role and responsibilities. Community posts and replies are visible to other eligible members. Services that provide hosting, email delivery, notifications, and audio or video may process information to deliver those functions.</p>
        </section>
        <section>
          <h2>Retention and your choices</h2>
          <p>You can change notification permissions in your device settings. For privacy questions or to withdraw a consent, contact MotherWell. To request deletion, use <Link href="/account-deletion">Account Deletion</Link>. Processing a request may involve verifying your account and checking which records must be retained.</p>
          <p>Record-specific retention periods, any legal retention exceptions, and the deletion timeframe are pending review.</p>
        </section>
        <section>
          <h2>Contact</h2>
          {email ? (
            <p>For privacy questions, email <a href={`mailto:${email}`}>{email}</a>.</p>
          ) : (
            <p>The privacy contact address is pending confirmation. See <Link href="/contact">Support</Link> for contact updates.</p>
          )}
        </section>
      </article>
    </SiteLayout>
  );
}
