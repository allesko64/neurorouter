import { SectionContainer } from "@/components/layout/SectionContainer";

type SectionPlaceholderProps = {
  id: string;
  eyebrow: string;
  title: string;
  description: string;
  tone?: "light" | "soft" | "dark";
};

const toneClass: Record<NonNullable<SectionPlaceholderProps["tone"]>, string> = {
  light: "bg-background",
  soft: "bg-background-soft",
  dark: "bg-dark text-white",
};

export function SectionPlaceholder({
  id,
  eyebrow,
  title,
  description,
  tone = "light",
}: SectionPlaceholderProps) {
  const isDark = tone === "dark";

  return (
    <SectionContainer
      id={id}
      className={[toneClass[tone], isDark ? "" : ""].join(" ")}
    >
      <p className={["eyebrow", isDark ? "!text-slate-300" : ""].join(" ")}>
        {eyebrow}
      </p>
      <h2
        className={[
          "mt-3 text-2xl sm:text-3xl md:text-4xl",
          isDark ? "!text-white" : "",
        ].join(" ")}
      >
        {title}
      </h2>
      <p className={["mt-4", isDark ? "text-slate-300" : "text-text-muted"].join(" ")}>
        {description}
      </p>
    </SectionContainer>
  );
}
