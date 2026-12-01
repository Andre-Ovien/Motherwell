/** Match Flutter's Unicode-rune limit rather than JavaScript UTF-16 units. */
export function messageTextWithinLimit(value: unknown): value is string {
  return typeof value === "string" && Array.from(value).length <= 4000;
}
