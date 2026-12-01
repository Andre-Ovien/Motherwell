export interface MemberProofCheck {
  roster: string;
  attempts: number;
  retryAt: number;
  conflict: boolean;
}

/** Give a newly opened phone time to publish its signed keys, then check at most once a minute. */
export function nextMemberProofCheck(
  prior: MemberProofCheck | null, roster: string, now: number,
): MemberProofCheck | null {
  const previous = prior?.roster === roster ? prior : null;
  if (previous && now < previous.retryAt) return null;
  const attempts = Math.min((previous?.attempts ?? 0) + 1, 5);
  const delay = Math.min(60_000, 5_000 * 2 ** (attempts - 1));
  return { roster, attempts, retryAt: now + delay, conflict: previous?.conflict ?? false };
}
