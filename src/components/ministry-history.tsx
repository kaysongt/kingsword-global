"use client";

import { useRef, useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";

const milestones = [
  ["1990", "The calling", "Dr. Kay Ijisesan received the call to raise a supernatural army."],
  ["1993", "The first fellowship", "Victory Christian Fellowship began, bringing believers together around the Word and the Spirit."],
  ["1997", "KingsWord begins", "KingsWord Ministries International was commissioned."],
  ["2004", "Apostolic ministry", "Dr. Kay was consecrated to the apostolic office."],
];

export function MinistryHistory() {
  const rail = useRef<HTMLOListElement>(null);
  const [start, setStart] = useState(true);
  const [end, setEnd] = useState(false);
  function move(direction: number) {
    const list = rail.current;
    if (!list) return;
    const step = list.children[1].getBoundingClientRect().left - list.children[0].getBoundingClientRect().left;
    list.scrollBy({ left: direction * step });
  }
  return (
    <section id="history" className="kw-history" aria-labelledby="kw-history-heading">
      <div className="kw-shell">
        <div className="kw-history-top">
          <h2 id="kw-history-heading">Our history</h2>
          <div>
            <button type="button" onClick={() => move(-1)} disabled={start} aria-label="Earlier years" aria-controls="kw-milestones">
              <ArrowLeft size={19} />
            </button>
            <button type="button" onClick={() => move(1)} disabled={end} aria-label="Later years" aria-controls="kw-milestones">
              <ArrowRight size={19} />
            </button>
          </div>
        </div>
        <ol id="kw-milestones" tabIndex={0} aria-label="KingsWord milestones" ref={rail}
          onScroll={({currentTarget: list}) => {
            setStart(list.scrollLeft < 2);
            setEnd(list.scrollLeft + list.clientWidth >= list.scrollWidth - 2);
          }}>
          {milestones.map(([year, title, description]) => (
            <li key={year}>
              <time dateTime={year}>{year}</time>
              <h3>{title}</h3>
              <p>{description}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
