import "./site-footer.css";
import { ChurchGiving } from "./church-giving";
import { CHURCH } from "@/lib/church";
import Image from "next/image";
import Link from "next/link";
import { getPublicContext, networkHomeHref } from "@/lib/public-context";
import {
  LOCATIONS,
  localHref,
  locationHref,
  NETWORK,
  type PublicContext,
} from "@/lib/locations";

export async function SiteFooter({
  context: supplied,
}: { context?: PublicContext } = {}) {
  const context = supplied ?? (await getPublicContext());
  const { location } = context;
  const home = await networkHomeHref();
  return (
    <footer className="kw-footer kw-footer-compact">
      <div className="kw-shell">
        <div className={location ? "kw-footer-main" : "kw-footer-main kw-footer-global"}>
          <div className="kw-footer-brand">
            <Link href={location ? localHref(context) : home} aria-label="KingsWord home">
              <Image
                src="/brand/kingsword-global.webp"
                width={175}
                height={117}
                alt="KingsWord Global"
              />
            </Link>
            <p>{location?.description ?? NETWORK.description}</p>
          </div>
          <nav aria-label="Locations in footer">
            <p>Our locations</p>
            {LOCATIONS.map((item) => (
              <Link
                key={item.slug}
                href={locationHref(item)}
                prefetch={false}
              >
                {item.name}
              </Link>
            ))}
            <Link href="/locations">All churches</Link>
          </nav>
          {!location && (
            <nav aria-label="KingsWord resources">
              <p>Grow in faith</p>
              <Link href="/about#creed">Our creed</Link>
              <Link href={`${home}#grow`}>Grow on the Go</Link>
              <a href={NETWORK.devotionalUrl}>Subscribe to the devotional</a>
              <a href={NETWORK.watchUrl}>Sermons</a>
              <a href={NETWORK.podcastUrl}>Podcast</a>
            </nav>
          )}
          <nav aria-label="Footer navigation">
            <p>Your next step</p>
            <Link href={localHref(context, "about")}>Our story</Link>
            <Link href={location ? localHref(context, "#visit") : "/locations"}>
              Plan a visit
            </Link>
            <Link href={localHref(context, "children")}>
              Children’s ministry
            </Link>
            <Link href={localHref(context, "contact")}>Contact</Link>
            {location?.slug === "chicago" && <>
              <Link href={localHref(context, "members")}>My Chicago</Link>
              <Link href={localHref(context, "groups")}>Small groups</Link>
              <Link href={localHref(context, "gatherings")}>Gatherings</Link>
              <a href={CHURCH.staffLogin}>Staff &amp; leaders</a>
            </>}
            {!location && <Link href="/giving">Give online</Link>}
            {location && (
              <ChurchGiving location={location} newTab>
                {location.bankTransfer ? "Bank details" : "Give online"}
              </ChurchGiving>
            )}
          </nav>
        </div>
        <div className="kw-footer-bottom">
          <span>
            © {new Date().getFullYear()}{" "}
            {location
              ? `KingsWord ${location.name}`
              : "KingsWord Ministries International"}
          </span>
          <span>People of the Word. People of the Spirit.</span>
          <Link href="/privacy">Privacy</Link>
        </div>
      </div>
    </footer>
  );
}
