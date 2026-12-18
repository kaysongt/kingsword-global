import Image from "next/image";
import { ArrowUpRight, Mail, Smartphone } from "lucide-react";
import { NETWORK } from "@/lib/locations";
import "./global-ministry.css";

const values = [
  ["S", "Spirit-filled", "We listen for the Holy Spirit’s guidance in everyday decisions."],
  ["U", "Uncompromising", "We turn to Scripture as our final authority."],
  ["P", "Powered by grace", "We depend on God’s grace to do what He calls us to do."],
  ["E", "Excellent", "We give our best, even in the things no one sees."],
  ["R", "Relevant", "We put our faith to work where our neighbours need us most."],
];

export function GlobalCreed() {
  return (
    <>
      <section id="creed" className="kw-creed kw-section" aria-labelledby="kw-creed-heading">
        <div className="kw-shell">
          <div>
            <h2 id="kw-creed-heading">Our creed</h2>
            <p>Across KingsWord and The New, we share a declaration of faith. It reminds us to follow the Holy Spirit, persevere in the face of fear and bring joy to our cities.</p>
            <a href={NETWORK.creedUrl} className="kw-text-link">
              Read the full creed <ArrowUpRight size={18} aria-hidden="true" />
            </a>
          </div>
          <blockquote cite={NETWORK.creedUrl}>
            “I am a Man of the Word, yielded to the Spirit, and committed to God’s purpose for my life.”
          </blockquote>
        </div>
      </section>
      <section className="kw-shell kw-section kw-global-values">
        <p className="kw-kicker">What guides us</p>
        <h2>Our core values</h2>
        <ul>
          {values.map(([letter, title, text]) => (
            <li key={letter}>
              <span aria-hidden="true">{letter}</span>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

export function GrowOnTheGo() {
  return (
    <section className="kw-growth kw-section" id="grow" aria-labelledby="kw-growth-heading">
      <div className="kw-shell">
        <div className="kw-growth-app">
          <p className="kw-kicker"><Smartphone size={17} aria-hidden="true" /> KingsWord Global app</p>
          <h2 id="kw-growth-heading">Grow on <em>the Go.</em></h2>
          <p>Take Sunday’s message into your week. Listen to a sermon on your commute, read a devotional or join a service live in the KingsWord Global app.</p>
          <div className="kw-app-downloads">
            <a href={NETWORK.appStoreUrl} className="kw-button">
              <span><small>iPhone &amp; iPad</small>App Store</span>
              <ArrowUpRight size={19} aria-hidden="true" />
            </a>
            <a href={NETWORK.playStoreUrl} className="kw-button">
              <span><small>Android</small>Google Play</span>
              <ArrowUpRight size={19} aria-hidden="true" />
            </a>
          </div>
        </div>
        <div className="kw-devotional" id="devotional">
          <Image src="/media/port-harcourt-family.webp" fill sizes="(max-width: 900px) 92vw, 48vw" alt="" />
          <div>
            <p className="kw-kicker"><Mail size={18} aria-hidden="true" /> By email</p>
            <h3>Daily Devotional</h3>
            <p>Start each day with a few quiet minutes in the Word. Get the KingsWord devotional in your inbox.</p>
            <a className="kw-button" href={NETWORK.devotionalUrl} aria-label="Subscribe to the Daily Devotional">
              Subscribe <ArrowUpRight size={17} aria-hidden="true" />
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
