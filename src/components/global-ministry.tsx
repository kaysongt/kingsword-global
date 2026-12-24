import Image from "next/image";
import { ArrowUpRight, Mail, Smartphone } from "lucide-react";
import { NETWORK } from "@/lib/locations";
import { MinistryHistory } from "./ministry-history";
import "./global-ministry.css";

const values = [
  ["S", "Spirit-filled", "We listen for the Holy Spirit’s guidance in everyday decisions."],
  ["U", "Uncompromising", "We turn to Scripture as our final authority."],
  ["P", "Powered by grace", "We depend on God’s grace to do what He calls us to do."],
  ["E", "Excellent", "We give our best, even in the things no one sees."],
  ["R", "Relevant", "We put our faith to work where our neighbours need us most."],
];

function ChurchCreed() {
  return (
    <section id="creed" className="kw-creed kw-section" aria-labelledby="kw-creed-heading">
      <div className="kw-shell">
        <div className="kw-creed-declaration">
          <h2 id="kw-creed-heading">Our Creed</h2>
          <blockquote>
            <p>I am KingsWord and I have no taste for mere religion without CHANGE. I live a result-oriented, purpose-driven life based on the principles in God’s Word.</p>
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
            <p>I am KingsWord and I LOVE THIS CHURCH!</p>
          </blockquote>
        </div>
        <aside className="kw-creed-meaning" aria-labelledby="kw-creed-meaning-heading">
          <h3 id="kw-creed-meaning-heading" className="kw-kicker">What it means</h3>
          <p>Our Creed embodies a commitment to living a transformative life rooted in the principles of God&apos;s Word. It emphasizes a proactive approach to faith, striving for tangible results and purposeful living.</p>
          <p>Central to this creed is a dedication to spiritual growth, resilience, and unwavering determination in facing challenges. It declares allegiance to God&apos;s purpose and mission, embracing a role in His supernatural army.</p>
          <p>The KMI {"{KingsWord Ministries International}"} creed embodies a spirit of perseverance, courage, and unwavering faith, asserting an unyielding resolve to overcome obstacles and achieve victory in Jesus&apos; name.</p>
          <p>It culminates with an expression of profound affection and commitment to the communal fellowship within the church.</p>
        </aside>
      </div>
    </section>
  );
}

export function GlobalCreed() {
  return (
    <>
      <MinistryHistory />
      <ChurchCreed />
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

// Global leadership is separate from each congregation’s local pastoral team.
const directors = [
  {
    name: "Pastor Dotun Oragbade",
    role: "Global Director of Operations",
    portrait: "/media/leadership/dotun-oragbade.webp",
    fullLength: true,
    bio: "Pastor Dotun is a sound teacher of God’s Word and a leadership coach. He and his wife, Pastor Buki Oragbade, serve as resident pastors of KingsWord International Church in Dallas. They are blessed with three children.",
  },
  {
    name: "Pastor Tunde Akinyemi",
    role: "Director of Operations, Africa",
    portrait: "/media/leadership/tunde-akinyemi.webp",
    bio: "Pastor Olatunde Akinyemi oversees KingsWord’s operations across Africa. A trained accountant, Pastor Tunde has a unique grace for leadership and for teaching God’s Word in depth. He and his wife, Pastor Oyindamola Akinyemi, provide regional oversight from their base in Lagos, Nigeria. They are blessed with three children.",
  },
];

export function GlobalLeadership() {
  return (
    <section className="kw-section kw-leadership" id="leadership" aria-labelledby="kw-leadership-title">
      <div className="kw-shell">
        <h2 id="kw-leadership-title">Meet our leaders</h2>
        <div className="kw-leadership-grid">
          <article className="kw-founders">
            <h3 className="kw-kicker">Founders</h3>
            <Image
              src="/media/leadership/dr-kay-and-pastor-may.jpg"
              alt="Dr. Kay and Pastor May Ijisesan"
              width={1000}
              height={685}
              sizes="(max-width: 900px) 95vw, (max-width: 1416px) 45vw, 620px"
            />
            <h4>Dr. Kay &amp; Pastor May Ijisesan</h4>
            <p>
              Together, Dr. Kay and Pastor May lead the KingsWord family of churches
              across Africa, Europe, and North America. Dr. Kay plants churches and
              encourages Christian creatives to express their faith through their work.
              Pastor May leads KingsWord Chicago and supports pastors’ wives through
              the Dear Pastor’s Wife initiative.
            </p>
          </article>
          <div className="kw-directors">
            <h3 className="kw-kicker">Directors of Operations</h3>
            <ul>
              {directors.map(({ name, role, portrait, fullLength, bio }) => (
                <li key={portrait}>
                  <div className="kw-director-photo" data-full-length={fullLength}>
                    <Image src={portrait} alt={name} width={1077} height={1179}
                      sizes={fullLength ? "248px" : "150px"} />
                  </div>
                  <div>
                    <h4>{name}</h4>
                    <p className="kw-director-role">{role}</p>
                  </div>
                  <p className="kw-director-bio">{bio}</p>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}

export function GrowOnTheGo() {
  return (
    <section className="kw-growth kw-section" id="grow" aria-labelledby="kw-growth-heading">
      <div className="kw-shell">
        <div className="kw-growth-app">
          <p className="kw-kicker"><Smartphone size={17} aria-hidden="true" /> KingsWord Global app</p>
          <h2 id="kw-growth-heading">Grow on <em>the Go.</em></h2>
          <p>Take Sunday’s message into your week. Listen to a sermon as you commute, read a devotional or join a live service from the KingsWord Global app.</p>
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
