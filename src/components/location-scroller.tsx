"use client";

import { ArrowRight, Pause, Play } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

const motionQuery = "(prefers-reduced-motion: reduce)";

function subscribeMotion(change: () => void) {
  const media = window.matchMedia(motionQuery);
  media.addEventListener("change", change);
  return () => media.removeEventListener("change", change);
}

type Props = {
  locations: { slug: string; name: string }[];
  active: number;
  onSelect: (index: number) => void;
};

export function LocationScroller({ locations, active, onSelect }: Props) {
  const viewport = useRef<HTMLDivElement>(null);
  const group = useRef<HTMLDivElement>(null);
  const [playOverride, setPlayOverride] = useState<boolean | null>(null);
  const reduced = useSyncExternalStore(subscribeMotion, () => window.matchMedia(motionQuery).matches, () => true);
  const playing = playOverride ?? !reduced;

  useEffect(() => {
    const view = viewport.current;
    const first = group.current;
    if (!view || !first) return;
    let width = 0;
    const measure = () => {
      const position = width ? (view.scrollLeft % width) / width : 0;
      width = first.offsetWidth;
      view.scrollLeft = width * (1 + position);
    };
    const wrap = () => {
      if (!width || view.matches(":focus-within")) return;
      if (view.scrollLeft < width / 2) view.scrollLeft += width;
      else if (view.scrollLeft >= width * 1.5) view.scrollLeft -= width;
    };
    const resize = new ResizeObserver(measure);
    resize.observe(first);
    measure();
    view.addEventListener("scroll", wrap, { passive: true });
    return () => { resize.disconnect(); view.removeEventListener("scroll", wrap); };
  }, []);

  useEffect(() => {
    const view = viewport.current;
    const first = group.current;
    if (!view || !first || !playing) return;

    let width = 0;
    let offsets: number[] = [];
    let fraction = 0;
    let lastIndex = -1;
    let previous = 0;
    let frame = 0;
    let visible = false;
    let interacting = false;
    let resumeAfter = 0;

    const resize = new ResizeObserver(() => {
      width = first.offsetWidth;
      offsets = Array.from(first.children, (item) => (item as HTMLElement).offsetLeft);
    });
    resize.observe(first);
    const intersection = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; });
    intersection.observe(view);
    const pointerDown = () => { interacting = true; };
    const pointerUp = () => { interacting = false; resumeAfter = performance.now() + 1800; };
    const wheel = () => { resumeAfter = performance.now() + 1800; };
    view.addEventListener("pointerdown", pointerDown);
    window.addEventListener("pointerup", pointerUp);
    window.addEventListener("pointercancel", pointerUp);
    view.addEventListener("wheel", wheel, { passive: true });

    function tick(now: number) {
      frame = requestAnimationFrame(tick);
      const elapsed = previous ? Math.min(now - previous, 60) : 0;
      previous = now;
      if (!view || !visible || !width || document.hidden || interacting || now < resumeAfter ||
        view.matches(":focus-within") || (window.matchMedia("(hover: hover)").matches && view.matches(":hover"))) return;
      // Accumulate subpixels so the speed stays constant on high-refresh and integer-scroll browsers.
      fraction += elapsed * 0.038;
      const pixels = Math.floor(fraction);
      if (!pixels) return;
      fraction -= pixels;
      const position = (view.scrollLeft + pixels) % width;
      view.scrollLeft += pixels;
      const next = offsets.findLastIndex((left) => left <= position + 1);
      if (next >= 0 && next !== lastIndex) {
        lastIndex = next;
        onSelect(next);
      }
    }
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      intersection.disconnect();
      view.removeEventListener("pointerdown", pointerDown);
      window.removeEventListener("pointerup", pointerUp);
      window.removeEventListener("pointercancel", pointerUp);
      view.removeEventListener("wheel", wheel);
    };
  }, [playing, onSelect]);

  return (
    <nav className="globe-location-bar" aria-label="Choose a KingsWord location">
      <span className="globe-bar-label">Choose a location <ArrowRight size={15} /></span>
      <div className="location-scroll-window" ref={viewport}>
        {[-1, 0, 1].map((copy) => (
          <div className="location-scroll-group" key={String(copy)} ref={copy ? undefined : group} aria-hidden={copy !== 0 || undefined}>
            {locations.map((location, index) => (
              <button key={location.slug} type="button" tabIndex={copy ? -1 : 0}
                className={active === index ? "is-active" : ""} aria-pressed={active === index}
                onMouseDown={copy ? (event) => event.preventDefault() : undefined}
                onClick={() => { setPlayOverride(false); onSelect(index); }}>
                {location.name}
              </button>
            ))}
          </div>
        ))}
      </div>
      <button className="location-scroll-toggle" type="button"
        aria-label={playing ? "Pause location scrolling" : "Play location scrolling"}
        title={playing ? "Pause scrolling" : "Play scrolling"}
        onClick={() => setPlayOverride(!playing)}>
        {playing ? <Pause size={16} /> : <Play size={16} />}
      </button>
    </nav>
  );
}
