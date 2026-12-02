type NeuroMarkProps = {
  className?: string;
  /** Pass empty string when adjacent visible text already names the brand. */
  title?: string;
};

/** Compact neuron-inspired mark used in the navbar/footer wordmark. */
export function NeuroMark({
  className = "h-7 w-7",
  title = "NEURO",
}: NeuroMarkProps) {
  const decorative = title === "";

  return (
    <svg
      className={className}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden={decorative ? true : undefined}
      role={decorative ? undefined : "img"}
    >
      {!decorative ? <title>{title}</title> : null}
      <circle cx="16" cy="16" r="5.25" fill="currentColor" />
      <circle cx="16" cy="16" r="2.1" fill="#fff" fillOpacity="0.92" />
      <path
        d="M16 4.5v4.2M16 23.3v4.2M4.5 16h4.2M23.3 16h4.2M7.6 7.6l3 3M21.4 21.4l3 3M24.4 7.6l-3 3M10.6 21.4l-3 3"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <circle cx="16" cy="4.5" r="1.35" fill="currentColor" />
      <circle cx="16" cy="27.5" r="1.35" fill="currentColor" />
      <circle cx="4.5" cy="16" r="1.35" fill="currentColor" />
      <circle cx="27.5" cy="16" r="1.35" fill="currentColor" />
      <circle cx="7.6" cy="7.6" r="1.2" fill="currentColor" />
      <circle cx="24.4" cy="24.4" r="1.2" fill="currentColor" />
      <circle cx="24.4" cy="7.6" r="1.2" fill="currentColor" />
      <circle cx="7.6" cy="24.4" r="1.2" fill="currentColor" />
    </svg>
  );
}
