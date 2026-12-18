"use client";

import { useRef, useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";

const milestones = [
  ["1990", "The calling", "Dr. Kay Ijisesan received the call to raise a supernatural army."],
  ["1993", "The first fellowship", "Victory Christian Fellowship began, bringing believers together around the Word and the Spirit."],
  ["1997", "KingsWord begins", "KingsWord Ministries International was commissioned."],
  ["2004", "Apostolic ministry", "Dr. Kay was consecrated to the apostolic office."],
  ["2018", "The New", "The New was commissioned as another expression of the KingsWord family."],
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

// KingsWord's saved Dallas site supplies the text. The global declaration
// allows each congregation to use the name of its own church family.
export function ChurchCreed() {
  const [family, setFamily] = useState("KingsWord");
  return (
    <section id="creed" className="kw-creed kw-section" aria-labelledby="kw-creed-heading">
      <div className="kw-shell">
        <div>
          <h2 id="kw-creed-heading">Our creed</h2>
          <p>We say these words together at KingsWord and The New. Choose your church to read along.</p>
          <div className="kw-creed-switch" role="group" aria-label="Church name for the creed">
            {["KingsWord", "The New"].map(name => (
              <button key={name} type="button" aria-pressed={family === name} onClick={() => setFamily(name)}>
                {name}
              </button>
            ))}
          </div>
        </div>
        <blockquote>
          <p>I am {family} and I have no taste for mere religion without CHANGE. I live a result-oriented, purpose-driven life based on the principles in God’s Word.</p>
          <p>I am a Man of the Word, yielded to the Spirit, and committed to God’s purpose for my life.</p>
          <p>I take my place in God’s Supernatural Army and His agenda for the earth and my generation. I bring great Joy to my City.</p>
          <p>As sure as God helps me</p>
          <strong>
            I WILL NEVER GIVE UP.<br />
            I WILL NOT CAVE IN.<br />
            I WILL NOT QUIT.<br />
            I WILL NOT FAIL.<br />
            I WILL NOT FEAR.<br />
            I WILL NOT DIE.
          </strong>
          <p>Until my job is done and victory is won in Jesus’ name.</p>
          <p>I am {family} and I LOVE THIS CHURCH!</p>
        </blockquote>
      </div>
    </section>
  );
}
