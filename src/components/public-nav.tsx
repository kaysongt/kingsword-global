import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { MobileNavigation } from "./mobile-navigation";
import { getPublicContext, networkHomeHref } from "@/lib/public-context";
import { localHref, type PublicContext } from "@/lib/locations";

export async function PublicNav({
  context: supplied,
}: { context?: PublicContext } = {}) {
  const context = supplied ?? (await getPublicContext());
  const { location } = context;
  const home = await networkHomeHref();
  const links = location?.slug === "chicago" ? [
    { label: "Chicago home", href: localHref(context) },
    { label: "Visit", href: localHref(context, "#visit") },
    { label: "Our story", href: localHref(context, "about") },
    { label: "Groups", href: localHref(context, "groups") },
    { label: "Gatherings", href: localHref(context, "gatherings") },
    { label: "Check in", href: localHref(context, "check-in") },
    { label: "My Chicago", href: localHref(context, "members") },
  ] : [
    { label: "Our story", href: localHref(context, "about") },
    { label: "Our locations", href: "/locations" },
    ...(location
      ? [{ label: "Plan a visit", href: localHref(context, "#visit") }]
      : [
          { label: "Our creed", href: "/about#creed" },
          { label: "Grow on the Go", href: `${home}#grow` },
          { label: "Daily devotional", href: `${home}#devotional` },
        ]),
    { label: "Connect", href: localHref(context, "contact") },
  ];
  return (
    <header className="kw-nav">
      <a href="#main-content" className="kw-skip">
        Skip to content
      </a>
      <div className="kw-shell kw-nav-inner">
        <Link
          href={home}
          className="kw-brand"
          aria-label="KingsWord home"
        >
          <Image
            src="/brand/kingsword-complete.png"
            width={154}
            height={100}
            alt="KingsWord Everywhere"
            preload
          />
          {location && (
            <span className="kw-brand-location">{location.name}</span>
          )}
        </Link>
        <nav className="kw-nav-links" aria-label="Primary navigation">
          {links.map((link) => (
            <Link key={link.href} href={link.href}>
              {link.label}
            </Link>
          ))}
          {location?.giveUrl && (
            <a
              className="kw-nav-action"
              href={location.giveUrl}
              target="_blank"
              rel="noopener noreferrer"
            >
              Give <ArrowUpRight size={14} />
            </a>
          )}
          {!location && <Link href="/giving" className="kw-nav-action kw-global-give">Give</Link>}
        </nav>
        {!location && <Link href="/giving" className="kw-nav-action kw-mobile-give">Give</Link>}
        <MobileNavigation>
          <nav aria-label="Mobile navigation">
            {links.map((link) => (
              <Link key={link.href} href={link.href}>
                {link.label}
              </Link>
            ))}
            {location?.giveUrl && (
              <a
                href={location.giveUrl}
                target="_blank"
                rel="noopener noreferrer"
              >
                Give
              </a>
            )}
          </nav>
        </MobileNavigation>
      </div>
    </header>
  );
}
