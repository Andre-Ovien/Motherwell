import type { Metadata } from "next";
import Link from "next/link";
import { LandingFooter } from "@/components/landing/landing-footer";
import { SiteLayout } from "@/components/layout/site-layout";
import { PageIntro } from "@/components/sections/page-intro";
import { deletionRequestUrl } from "@/lib/public-contact";

export const metadata: Metadata = {
  title: "Account Deletion",
  description: "How to request deletion of your MotherWell member account and associated data.",
};

export default function AccountDeletionPage() {
  const requestUrl = deletionRequestUrl();

  return (
    <SiteLayout footer={<LandingFooter topHref="#main-content" />}>
      <PageIntro eyebrow="Your account" title="Account Deletion">
        <p>Request review for deletion of your MotherWell account and associated personal data.</p>
      </PageIntro>
      <div className="container policy-content">
        <section>
          <h2>Submit a request</h2>
          {requestUrl ? (
            <>
              <p>Have the email address and password for your verified MotherWell account ready. The request form will ask you to confirm your choice.</p>
              <a className="button" href={requestUrl}>Open request form</a>
            </>
          ) : (
            <p>Online requests are currently unavailable. Visit <Link href="/contact">Support</Link> if you need help with your account.</p>
          )}
        </section>
        <section>
          <h2>What happens after you submit</h2>
          <ol>
            <li>The account service verifies your credentials and creates a request for review.</li>
            <li>Your account stays active and its data stays in place during the review.</li>
            <li>Account closure can end access to the app. Records that must be kept may remain after closure.</li>
          </ol>
          <p>See the <Link href="/privacy">Privacy Policy</Link> for information about account data and retention.</p>
        </section>
        <section>
          <h2>Need help accessing your account?</h2>
          <p>Use Forgot password on the app’s sign-in screen, or visit <Link href="/contact">Support</Link> for help recovering access.</p>
        </section>
      </div>
    </SiteLayout>
  );
}
