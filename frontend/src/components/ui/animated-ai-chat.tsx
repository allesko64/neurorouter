"use client";

import {
  useEffect,
  useRef,
  useCallback,
  useTransition,
  useState,
  forwardRef,
  type ReactNode,
  type TextareaHTMLAttributes,
  type KeyboardEvent,
} from "react";
import { cn } from "@/lib/utils";
import {
  MAX_QUERY_LENGTH,
  validateQuery,
} from "@/lib/input-validation";
import {
  ArrowUpRight,
  CircleDollarSign,
  ShieldAlert,
  Scale,
  Sparkles,
  Paperclip,
  SendIcon,
  XIcon,
  LoaderIcon,
  Command,
  Route,
} from "lucide-react";
import { motion, AnimatePresence } from "motion/react";

interface UseAutoResizeTextareaProps {
  minHeight: number;
  maxHeight?: number;
}

function useAutoResizeTextarea({
  minHeight,
  maxHeight,
}: UseAutoResizeTextareaProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const adjustHeight = useCallback(
    (reset?: boolean) => {
      const textarea = textareaRef.current;
      if (!textarea) return;

      if (reset) {
        textarea.style.height = `${minHeight}px`;
        return;
      }

      textarea.style.height = `${minHeight}px`;
      const newHeight = Math.max(
        minHeight,
        Math.min(textarea.scrollHeight, maxHeight ?? Number.POSITIVE_INFINITY),
      );

      textarea.style.height = `${newHeight}px`;
    },
    [minHeight, maxHeight],
  );

  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = `${minHeight}px`;
    }
  }, [minHeight]);

  useEffect(() => {
    const handleResize = () => adjustHeight();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, [adjustHeight]);

  return { textareaRef, adjustHeight };
}

export interface CommandSuggestion {
  icon: ReactNode;
  label: string;
  description: string;
  prefix: string;
  /** Full prompt inserted when selected (NEURO presets). */
  prompt?: string;
}

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  containerClassName?: string;
  showRing?: boolean;
}

const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, containerClassName, showRing = true, ...props }, ref) => {
    const [isFocused, setIsFocused] = useState(false);

    return (
      <div className={cn("relative", containerClassName)}>
        <textarea
          className={cn(
            "flex min-h-[80px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm",
            "transition-all duration-200 ease-in-out",
            "placeholder:text-muted-foreground",
            "disabled:cursor-not-allowed disabled:opacity-50",
            showRing
              ? "focus-visible:outline-none focus-visible:ring-0 focus-visible:ring-offset-0"
              : "",
            className,
          )}
          ref={ref}
          onFocus={(e) => {
            setIsFocused(true);
            props.onFocus?.(e);
          }}
          onBlur={(e) => {
            setIsFocused(false);
            props.onBlur?.(e);
          }}
          {...props}
        />

        {showRing && isFocused ? (
          <motion.span
            className="pointer-events-none absolute inset-0 rounded-md ring-2 ring-sky-400/30 ring-offset-0"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
          />
        ) : null}
      </div>
    );
  },
);
Textarea.displayName = "Textarea";

const DEFAULT_COMMANDS: CommandSuggestion[] = [
  {
    icon: <CircleDollarSign className="h-4 w-4" />,
    label: "Simple",
    description: "Route 1 · fast small model",
    prefix: "/simple",
    prompt: "What is the capital of France?",
  },
  {
    icon: <Sparkles className="h-4 w-4" />,
    label: "Knowledge",
    description: "Route 2 · medium + RAG",
    prefix: "/knowledge",
    prompt: "Summarise how NeuroRoute stores embeddings for retrieval.",
  },
  {
    icon: <Scale className="h-4 w-4" />,
    label: "Complex",
    description: "Route 3 · large + verifier",
    prefix: "/complex",
    prompt: "Derive a closed-form expression for the Fibonacci recurrence.",
  },
  {
    icon: <ArrowUpRight className="h-4 w-4" />,
    label: "Uncertain",
    description: "Escalate up when unsure",
    prefix: "/uncertain",
    prompt: "Is this sales copy clearer as a short FAQ or a single paragraph?",
  },
  {
    icon: <ShieldAlert className="h-4 w-4" />,
    label: "High-risk",
    description: "Risk floor → Route 3",
    prefix: "/risk",
    prompt: "Flag liability risks in this sample employment-contract clause.",
  },
];

export type AnimatedAIChatProps = {
  value?: string;
  onChange?: (value: string) => void;
  onSend?: (value: string) => void;
  isSending?: boolean;
  disabled?: boolean;
  title?: string;
  subtitle?: string;
  placeholder?: string;
  commands?: CommandSuggestion[];
  className?: string;
  /** Compact embed for the demo workbench (no full-screen shell). */
  embedded?: boolean;
};

export function AnimatedAIChat({
  value: controlledValue,
  onChange,
  onSend,
  isSending = false,
  disabled = false,
  title = "How should NEURO route this?",
  subtitle = "Ask a question or pick a route preset",
  placeholder = "Ask NEURO a question…",
  commands = DEFAULT_COMMANDS,
  className,
  embedded = false,
}: AnimatedAIChatProps) {
  const [internalValue, setInternalValue] = useState("");
  const value = controlledValue ?? internalValue;
  const commandMode = value.startsWith("/") && !value.includes(" ");
  const [paletteDismissed, setPaletteDismissed] = useState(false);
  const [paletteForced, setPaletteForced] = useState(false);
  const [activeSuggestion, setActiveSuggestion] = useState(-1);
  const showCommandPalette =
    paletteForced || (commandMode && !paletteDismissed);

  const setValue = (next: string) => {
    onChange?.(next);
    if (controlledValue === undefined) setInternalValue(next);
    const nextCommandMode = next.startsWith("/") && !next.includes(" ");
    if (!nextCommandMode) {
      setPaletteDismissed(false);
      setPaletteForced(false);
    } else {
      setPaletteDismissed(false);
      const matchingSuggestionIndex = commands.findIndex((cmd) =>
        cmd.prefix.startsWith(next),
      );
      setActiveSuggestion(
        matchingSuggestionIndex >= 0 ? matchingSuggestionIndex : -1,
      );
    }
  };

  const [attachments, setAttachments] = useState<string[]>([]);
  const [, startTransition] = useTransition();
  const [mousePosition, setMousePosition] = useState({ x: 0, y: 0 });
  const [validationError, setValidationError] = useState<string | null>(null);
  const { textareaRef, adjustHeight } = useAutoResizeTextarea({
    minHeight: 60,
    maxHeight: 200,
  });
  const [inputFocused, setInputFocused] = useState(false);
  const commandPaletteRef = useRef<HTMLDivElement>(null);
  const typing = isSending;
  const nearLimit = value.length >= MAX_QUERY_LENGTH * 0.9;
  useEffect(() => {
    if (!embedded) return;
    const handleMouseMove = (e: MouseEvent) => {
      setMousePosition({ x: e.clientX, y: e.clientY });
    };
    window.addEventListener("mousemove", handleMouseMove);
    return () => window.removeEventListener("mousemove", handleMouseMove);
  }, [embedded]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      const commandButton = document.querySelector("[data-command-button]");
      if (
        commandPaletteRef.current &&
        !commandPaletteRef.current.contains(target) &&
        !commandButton?.contains(target)
      ) {
        setPaletteDismissed(true);
        setPaletteForced(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const applyCommand = (index: number) => {
    const selected = commands[index];
    if (!selected) return;
    const next = selected.prompt ?? `${selected.prefix} `;
    setValue(next);
    setValidationError(null);
    setPaletteDismissed(true);
    setPaletteForced(false);
    adjustHeight();
  };

  const handleSendMessage = () => {
    if (typing || disabled) return;
    const checked = validateQuery(value);
    if (!checked.ok) {
      setValidationError(checked.error);
      return;
    }
    setValidationError(null);
    startTransition(() => {
      onSend?.(checked.value);
      if (!onSend) {
        setValue("");
        adjustHeight(true);
      }
    });
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (showCommandPalette) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setActiveSuggestion((prev) =>
          prev < commands.length - 1 ? prev + 1 : 0,
        );
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setActiveSuggestion((prev) =>
          prev > 0 ? prev - 1 : commands.length - 1,
        );
      } else if (e.key === "Tab" || e.key === "Enter") {
        e.preventDefault();
        if (activeSuggestion >= 0) applyCommand(activeSuggestion);
      } else if (e.key === "Escape") {
        e.preventDefault();
        setPaletteDismissed(true);
        setPaletteForced(false);
      }
      return;
    }

    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleAttachFile = () => {
    const mockFileName = `context-${Math.floor(Math.random() * 1000)}.txt`;
    setAttachments((prev) => [...prev, mockFileName]);
  };

  const shell = (
    <div className={cn("relative z-10 w-full space-y-8", className)}>
      <div className="space-y-3 text-center">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1, duration: 0.45 }}
          className="inline-block"
        >
          <h2 className="bg-gradient-to-r from-white/95 to-white/45 bg-clip-text px-1 pb-1 font-[family-name:var(--font-space-grotesk)] text-xl font-semibold tracking-tight text-transparent break-words sm:text-2xl md:text-3xl">
            {title}
          </h2>
          <motion.div
            className="h-px bg-gradient-to-r from-transparent via-sky-300/35 to-transparent"
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: "100%", opacity: 1 }}
            transition={{ delay: 0.35, duration: 0.7 }}
          />
        </motion.div>
        <p className="text-sm text-white/45">{subtitle}</p>
      </div>

      <motion.div
        className="relative rounded-2xl border border-white/[0.08] bg-white/[0.03] shadow-2xl backdrop-blur-2xl"
        initial={{ scale: 0.98, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ delay: 0.05 }}
      >
        <AnimatePresence>
          {showCommandPalette ? (
            <motion.div
              ref={commandPaletteRef}
              className="absolute right-4 bottom-full left-4 z-50 mb-2 overflow-hidden rounded-lg border border-white/10 bg-[#020617]/95 shadow-lg backdrop-blur-xl"
              initial={{ opacity: 0, y: 5 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 5 }}
              transition={{ duration: 0.15 }}
            >
              <div className="py-1">
                {commands.map((suggestion, index) => (
                  <button
                    key={suggestion.prefix}
                    type="button"
                    className={cn(
                      "flex w-full items-center gap-2 px-3 py-2 text-left text-xs transition-colors",
                      activeSuggestion === index
                        ? "bg-sky-400/15 text-white"
                        : "text-white/70 hover:bg-white/5",
                    )}
                    onClick={() => applyCommand(index)}
                  >
                    <div className="flex h-5 w-5 items-center justify-center text-sky-300/80">
                      {suggestion.icon}
                    </div>
                    <div className="font-medium">{suggestion.label}</div>
                    <div className="ml-1 text-xs text-white/35">
                      {suggestion.prefix}
                    </div>
                  </button>
                ))}
              </div>
            </motion.div>
          ) : null}
        </AnimatePresence>

        <div className="p-4">
          <Textarea
            ref={textareaRef}
            value={value}
            disabled={disabled || typing}
            maxLength={MAX_QUERY_LENGTH}
            aria-invalid={validationError ? true : undefined}
            aria-describedby={
              validationError ? "neuro-query-validation" : undefined
            }
            onChange={(e) => {
              const next = e.target.value.slice(0, MAX_QUERY_LENGTH);
              setValue(next);
              if (validationError) {
                const checked = validateQuery(next);
                setValidationError(checked.ok ? null : checked.error);
              }
              adjustHeight();
            }}
            onKeyDown={handleKeyDown}
            onFocus={() => setInputFocused(true)}
            onBlur={() => setInputFocused(false)}
            placeholder={placeholder}
            containerClassName="w-full"
            className={cn(
              "min-h-[60px] w-full resize-none border-none bg-transparent px-4 py-3",
              "text-sm text-white/90",
              "placeholder:text-white/25",
              "focus:outline-none",
            )}
            style={{ overflow: "hidden" }}
            showRing={false}
          />
          {validationError ? (
            <p
              id="neuro-query-validation"
              className="mt-2 px-4 text-xs text-rose-300"
              role="alert"
            >
              {validationError}
            </p>
          ) : null}
        </div>

        <AnimatePresence>
          {attachments.length > 0 ? (
            <motion.div
              className="flex flex-wrap gap-2 px-4 pb-3"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
            >
              {attachments.map((file, index) => (
                <motion.div
                  key={file}
                  className="flex items-center gap-2 rounded-lg bg-white/[0.04] px-3 py-1.5 text-xs text-white/70"
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.9 }}
                >
                  <span>{file}</span>
                  <button
                    type="button"
                    onClick={() =>
                      setAttachments((prev) =>
                        prev.filter((_, i) => i !== index),
                      )
                    }
                    className="text-white/40 transition-colors hover:text-white"
                  >
                    <XIcon className="h-3 w-3" />
                  </button>
                </motion.div>
              ))}
            </motion.div>
          ) : null}
        </AnimatePresence>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.06] p-3 sm:gap-4 sm:p-4">
          <div className="flex min-w-0 flex-wrap items-center gap-1 sm:gap-2">
            <motion.button
              type="button"
              onClick={handleAttachFile}
              whileTap={{ scale: 0.94 }}
              className="rounded-lg p-2 text-white/40 transition-colors hover:text-white/90"
              aria-label="Attach context"
            >
              <Paperclip className="h-4 w-4" />
            </motion.button>
            <motion.button
              type="button"
              data-command-button
              onClick={(e) => {
                e.stopPropagation();
                if (showCommandPalette) {
                  setPaletteDismissed(true);
                  setPaletteForced(false);
                } else {
                  setPaletteDismissed(false);
                  setPaletteForced(true);
                }
              }}
              whileTap={{ scale: 0.94 }}
              className={cn(
                "rounded-lg p-2 text-white/40 transition-colors hover:text-white/90",
                showCommandPalette && "bg-white/10 text-white/90",
              )}
              aria-label="Route commands"
            >
              <Command className="h-4 w-4" />
            </motion.button>
            <span className="hidden items-center gap-1.5 text-xs text-white/35 sm:inline-flex">
              <Route className="h-3.5 w-3.5" />
              / for presets
            </span>
            <span
              className={cn(
                "text-[11px] tabular-nums sm:text-xs",
                nearLimit ? "text-amber-300/90" : "text-white/30",
              )}
              aria-live="polite"
            >
              {value.length.toLocaleString()}/
              {MAX_QUERY_LENGTH.toLocaleString()}
            </span>
          </div>

          <motion.button
            type="button"
            onClick={handleSendMessage}
            whileHover={{ scale: 1.01 }}
            whileTap={{ scale: 0.98 }}
            disabled={typing || disabled || !value.trim() || !!validationError}
            className={cn(
              "flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-all sm:px-4",
              value.trim() && !validationError
                ? "bg-white text-[#020617] shadow-lg shadow-sky-400/15"
                : "bg-white/[0.05] text-white/40",
            )}
          >
            {typing ? (
              <LoaderIcon className="h-4 w-4 animate-[spin_2s_linear_infinite]" />
            ) : (
              <SendIcon className="h-4 w-4" />
            )}
            <span>{typing ? "Routing…" : "Route"}</span>
          </motion.button>
        </div>
      </motion.div>

      <div className="flex flex-wrap items-center justify-center gap-2">
        {commands.map((suggestion, index) => (
          <motion.button
            key={suggestion.prefix}
            type="button"
            onClick={() => applyCommand(index)}
            disabled={typing || disabled}
            className="group relative flex items-center gap-2 rounded-lg bg-white/[0.03] px-3 py-2 text-sm text-white/60 transition-all hover:bg-white/[0.07] hover:text-white/90 disabled:opacity-40"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.06 }}
          >
            {suggestion.icon}
            <span>{suggestion.label}</span>
          </motion.button>
        ))}
      </div>

      <AnimatePresence>
        {typing ? (
          <motion.div
            className="flex justify-center"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
          >
            <div className="inline-flex items-center gap-3 rounded-full border border-white/[0.08] bg-white/[0.03] px-4 py-2 shadow-lg backdrop-blur-xl">
              <div className="flex h-7 w-8 items-center justify-center rounded-full bg-sky-400/15 text-center">
                <span className="text-[0.65rem] font-semibold tracking-wide text-sky-100">
                  NR
                </span>
              </div>
              <div className="flex items-center gap-2 text-sm text-white/70">
                <span>Routing</span>
                <TypingDots />
              </div>
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>

      {inputFocused && !embedded ? (
        <motion.div
          className="pointer-events-none fixed z-0 h-[50rem] w-[50rem] rounded-full bg-gradient-to-r from-sky-500 via-blue-500 to-indigo-600 opacity-[0.04] blur-[96px]"
          animate={{
            x: mousePosition.x - 400,
            y: mousePosition.y - 400,
          }}
          transition={{
            type: "spring",
            damping: 25,
            stiffness: 150,
            mass: 0.5,
          }}
        />
      ) : null}
    </div>
  );

  if (embedded) {
    return <div className="relative w-full">{shell}</div>;
  }

  return (
    <div className="lab-bg relative flex min-h-screen w-full flex-col items-center justify-center overflow-hidden bg-transparent p-6 text-white">
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute top-0 left-1/4 h-96 w-96 animate-pulse rounded-full bg-sky-500/10 blur-[128px]" />
        <div className="absolute right-1/4 bottom-0 h-96 w-96 animate-pulse rounded-full bg-indigo-500/10 blur-[128px] delay-700" />
        <div className="absolute top-1/4 right-1/3 h-64 w-64 animate-pulse rounded-full bg-blue-500/10 blur-[96px] delay-1000" />
      </div>
      <div className="relative mx-auto w-full max-w-2xl">{shell}</div>
    </div>
  );
}

function TypingDots() {
  return (
    <div className="ml-1 flex items-center">
      {[1, 2, 3].map((dot) => (
        <motion.div
          key={dot}
          className="mx-0.5 h-1.5 w-1.5 rounded-full bg-sky-200/90"
          initial={{ opacity: 0.3 }}
          animate={{
            opacity: [0.3, 0.9, 0.3],
            scale: [0.85, 1.1, 0.85],
          }}
          transition={{
            duration: 1.2,
            repeat: Infinity,
            delay: dot * 0.15,
            ease: "easeInOut",
          }}
        />
      ))}
    </div>
  );
}

export default AnimatedAIChat;
