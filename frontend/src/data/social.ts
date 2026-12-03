export type SocialLink = {
  id: "x" | "github" | "linkedin";
  label: string;
  href: string;
};

export const socialLinks: SocialLink[] = [
  {
    id: "x",
    label: "X",
    href: "https://x.com/ayush__64",
  },
  {
    id: "github",
    label: "GitHub",
    href: "https://github.com/allesko64/neurorouter",
  },
  {
    id: "linkedin",
    label: "LinkedIn",
    href: "https://www.linkedin.com/in/ayush-sharma-5b7938282",
  },
];
