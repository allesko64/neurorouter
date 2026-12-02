import type { ElementType, ReactNode } from "react";

type SectionContainerProps = {
  id?: string;
  children: ReactNode;
  as?: ElementType;
  className?: string;
  innerClassName?: string;
  padded?: boolean;
};

export function SectionContainer({
  id,
  children,
  as: Tag = "section",
  className = "",
  innerClassName = "",
  padded = true,
}: SectionContainerProps) {
  return (
    <Tag
      id={id}
      className={[padded ? "section-pad" : "", className].filter(Boolean).join(" ")}
    >
      <div className={["container-page", innerClassName].filter(Boolean).join(" ")}>
        {children}
      </div>
    </Tag>
  );
}
