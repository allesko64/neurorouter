"use client";

import { useEffect, useRef, useState } from "react";

type Handle = {
  pause: () => void;
  resume: () => void;
  dispose: () => void;
};

export function RoutingLoopFilm() {
  const hostRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<Handle | null>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReducedMotion(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    if (reducedMotion) return;
    const host = hostRef.current;
    if (!host) return;

    let cancelled = false;
    let io: IntersectionObserver | null = null;

    (async () => {
      try {
        const { mountRoutingLoopWhenReady } = await import(
          "@/scenes/routing-loop/mountRoutingLoop.js"
        );
        if (cancelled || !hostRef.current) return;
        const handle = await mountRoutingLoopWhenReady(hostRef.current, {
          dpr: 1.75,
        });
        if (cancelled) {
          handle.dispose();
          return;
        }
        handleRef.current = handle;
        setReady(true);

        io = new IntersectionObserver(
          ([entry]) => {
            if (!handleRef.current) return;
            if (entry?.isIntersecting) handleRef.current.resume();
            else handleRef.current.pause();
          },
          { rootMargin: "120px 0px", threshold: 0.02 },
        );
        io.observe(hostRef.current);
        requestAnimationFrame(() => handleRef.current?.resume());
      } catch {
        if (!cancelled) setFailed(true);
      }
    })();

    return () => {
      cancelled = true;
      io?.disconnect();
      handleRef.current?.dispose();
      handleRef.current = null;
    };
  }, [reducedMotion]);

  if (reducedMotion || failed) {
    return (
      <div className="routing-loop" aria-hidden="true">
        <div className="routing-loop-frame routing-loop-static">
          <p className="routing-loop-caption">One request, three roads</p>
          <p className="routing-loop-static-copy">
            A request enters the router, signals fire, and the path opens toward
            the cheapest fast route.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="routing-loop">
      <div className="routing-loop-frame">
        <div
          ref={hostRef}
          className="routing-loop-canvas"
          role="img"
          aria-label="Silent looping papercraft film: one request travelling through the NEURO router"
        />
        {!ready && <div className="routing-loop-skeleton" aria-hidden />}
        <p className="routing-loop-caption">One request, three roads</p>
      </div>
    </div>
  );
}
