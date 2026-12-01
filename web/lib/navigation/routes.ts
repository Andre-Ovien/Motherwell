import type { NavigationItem, StaffSection } from "@/types/navigation";

export const publicNavigation = [
  { label: "Home", href: "/" },
  { label: "The program", href: "/program" },
  { label: "About", href: "/about" },
  { label: "Support", href: "/contact" },
] as const satisfies readonly NavigationItem[];

export const appStoreLinks = [
  { label: "Support", href: "/contact" },
  { label: "Privacy Policy", href: "/privacy" },
  { label: "Account Deletion", href: "/account-deletion" },
] as const satisfies readonly NavigationItem[];

export const staffSections = [
  {
    key: "members", label: "Members", href: "/staff/members",
    heading: "A clear view of every member.",
    description: "A dedicated place for enrollment review and member administration.",
    preparation: ["Enrollment status and eligibility", "Member details and consent history", "Account and program access"],
  },
  {
    key: "check-ins", label: "Check-ins", href: "/staff/check-ins",
    heading: "Make room for thoughtful review.",
    description: "A focused workspace for the care team's check-in review workflow.",
    preparation: ["Submitted wellness check-ins", "Assigned care-team reviews", "Documented follow-up and outcomes"],
  },
  {
    key: "concerns", label: "Concerns", href: "/staff/concerns",
    heading: "Keep follow-up in focus.",
    description: "A dedicated workflow for care-team concern review and escalation.",
    preparation: ["Concern review and assignment", "Clinical escalation workflow", "Authorized follow-up history"],
  },
  {
    key: "moderation", label: "Moderation", href: "/staff/moderation",
    heading: "Care for the community, too.",
    description: "A separate space for community reporting and moderation decisions.",
    preparation: ["Reported posts and comments", "Moderation cases and decisions", "Group-session safety workflows"],
  },
  {
    key: "programs", label: "Programs", href: "/staff/programs",
    heading: "Give the program a steady home.",
    description: "An administration workspace for program information and delivery.",
    preparation: ["Published program content", "Announcements and sessions", "Enrollment and consent versions"],
  },
] as const satisfies readonly StaffSection[];
