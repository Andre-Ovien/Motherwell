function configuredEmail(value: string | undefined) {
  const email = value?.trim();
  return email && /^[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(email)
    ? email
    : undefined;
}

export function supportEmail() {
  return configuredEmail(process.env.MATERCOVE_SUPPORT_EMAIL) ?? "support@matercove.health";
}

export function privacyEmail() {
  return configuredEmail(process.env.MATERCOVE_PRIVACY_EMAIL) ?? supportEmail();
}

export function deletionRequestUrl() {
  const configured = process.env.MATERCOVE_ACCOUNT_DELETION_URL?.trim();
  if (!configured) return;

  try {
    const url = new URL(configured);
    const localPreview =
      process.env.NODE_ENV !== "production" &&
      url.protocol === "http:" &&
      url.hostname === "127.0.0.1";
    if (
      (url.protocol === "https:" || localPreview) &&
      url.pathname === "/account-deletion/request/" &&
      !url.username && !url.password && !url.search && !url.hash
    ) {
      return url.href;
    }
  } catch {
    return;
  }
}
