"use client";

import Image from "next/image";
import { ArrowLeft, ArrowRight, Pause, Play } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { ChurchPhoto } from "@/lib/location-media";
import "./community-slideshow.css";

function position(track: HTMLUListElement) {
  const first = track.children[0] as HTMLElement;
  const second = track.children[1] as HTMLElement | undefined;
  const step = second ? second.offsetLeft - first.offsetLeft : track.clientWidth;
  const last = step ? Math.round((track.scrollWidth - track.clientWidth) / step) : 0;
  const start = step ? Math.round(track.scrollLeft / step) : 0;
  return { step, last, start: Math.min(last, Math.max(0, start)) };
}

function move(track: HTMLUListElement, delta: number) {
  const { start, last, step } = position(track);
  const next = start + delta;
  // Snap across the ends instead of sweeping back over the entire album.
  const wrap = next < 0 || next > last;
  const index = next < 0 ? last : next > last ? 0 : next;
  track.scrollTo({ left: step * index, behavior: wrap ? "instant" : "auto" });
}

export function CommunitySlideshow({ name, photos }: { name: string; photos: readonly ChurchPhoto[] }) {
  const rail = useRef<HTMLUListElement>(null);
  const trackId = useId();
  const [start, setStart] = useState(0);
  const [last, setLast] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [visible, setVisible] = useState(false);
  const [hovered, setHovered] = useState(false);

  useEffect(() => {
    const track = rail.current!;
    const update = () => {
      const { start, last } = position(track);
      setStart(start);
      setLast(last);
    };
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onMotion = () => setPlaying(!motion.matches);
    onMotion();
    const resize = new ResizeObserver(update);
    const viewport = new IntersectionObserver(([entry]) => setVisible(entry.intersectionRatio >= 0.35), { threshold: 0.35 });
    resize.observe(track);
    viewport.observe(track);
    motion.addEventListener("change", onMotion);
    track.addEventListener("scroll", update, { passive: true });
    return () => {
      resize.disconnect();
      viewport.disconnect();
      motion.removeEventListener("change", onMotion);
      track.removeEventListener("scroll", update);
    };
  }, []);

  useEffect(() => {
    if (!playing || !visible || hovered || !last) return;
    const timer = window.setInterval(() => {
      if (!document.hidden && rail.current) move(rail.current, 1);
    }, 5500);
    return () => window.clearInterval(timer);
  }, [playing, visible, hovered, last]);

  function browse(delta: number) {
    setPlaying(false);
    if (rail.current) move(rail.current, delta);
  }

  const count = photos.length - last;
  return (
    <div className="kw-slideshow" role="region" aria-roledescription="carousel" aria-label={`KingsWord ${name} photos`}>
      <ul id={trackId} ref={rail} tabIndex={0} className="kw-photo-track" aria-label={`Photos from ${name}`}
        onFocus={() => setPlaying(false)}
        onPointerDown={() => setPlaying(false)}
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        onWheel={event => { if (event.deltaX) setPlaying(false); }}
        onKeyDown={event => {
          if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
          event.preventDefault();
          browse(event.key === "ArrowRight" ? 1 : -1);
        }}>
        {photos.map(photo => (
          <li key={photo.src}>
            <Image src={photo.src} alt={photo.alt} fill sizes="(max-width: 640px) 95vw, (max-width: 960px) 48vw, (max-width: 1420px) 32vw, 428px" />
          </li>
        ))}
      </ul>
      {last > 0 && (
        <div className="kw-photo-controls">
          <span aria-live={playing ? "off" : "polite"} aria-atomic="true">
            <span className="sr-only">Photos </span>
            {start + 1}{count > 1 && `–${start + count}`} / {photos.length}
          </span>
          <div className="kw-photo-progress" aria-hidden="true">
            <div style={{ width: `${100 * count / photos.length}%`, transform: `translateX(${100 * start / count}%)` }} />
          </div>
          <div className="kw-photo-buttons">
            <button type="button" aria-label="Previous photo" aria-controls={trackId} onClick={() => browse(-1)}>
              <ArrowLeft size={19} />
            </button>
            <button type="button" aria-label={playing ? "Pause slideshow" : "Play slideshow"} aria-controls={trackId} onClick={() => setPlaying(value => !value)}>
              {playing ? <Pause size={16} /> : <Play size={16} />}
            </button>
            <button type="button" aria-label="Next photo" aria-controls={trackId} onClick={() => browse(1)}>
              <ArrowRight size={19} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
