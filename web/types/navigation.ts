export interface NavigationItem {
  readonly label: string;
  readonly href: string;
}

export type StaffSectionKey =
  | "members"
  | "check-ins"
  | "concerns"
  | "moderation"
  | "programs";

export interface StaffSection {
  readonly key: StaffSectionKey;
  readonly label: string;
  readonly href: `/staff/${StaffSectionKey}`;
  readonly heading: string;
  readonly description: string;
  readonly preparation: readonly string[];
}
