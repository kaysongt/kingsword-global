import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, Globe2 } from "lucide-react";
import { SiteFrame } from "@/components/location-site";
import { LOCATIONS, NETWORK } from "@/lib/locations";
import { getPublicContext } from "@/lib/public-context";
import "./giving.css";

export const metadata = {
  title: "Give",
  description: "Give to your local KingsWord church or support missions and church planting around the world.",
};

export default async function GivingPage() {
  const { customDomain } = await getPublicContext();
  const churches = LOCATIONS.filter((location) => location.giveUrl)
    .sort((a, b) => a.name.localeCompare(b.name, "en"));

  return (
    <SiteFrame context={{ basePath: "", customDomain }}>
      <div className="kw-shell kw-giving">
        <p className="kw-kicker">Giving</p>
        <h1>Give to <em>KingsWord.</em></h1>
        <div className="kw-giving-choices">
          <section className="kw-giving-world">
            <Image
              src="/media/nigeria-worship.jpg"
              fill
              preload
              sizes="(max-width: 800px) 94vw, 46vw"
              alt=""
            />
            <span><Globe2 size={18} aria-hidden="true" /> Worldwide</span>
            <div>
              <h2>Global missions</h2>
              <p>Help KingsWord plant new churches and bring the gospel to more communities around the world.</p>
              <a className="kw-button" href={NETWORK.giveUrl}>
                Give to global missions <ArrowUpRight size={18} aria-hidden="true" />
              </a>
            </div>
          </section>
          <section className="kw-giving-local">
            <h2>Your local church</h2>
            <p>Select your church to open its giving options.</p>
            <ul>
              {churches.map(({ name, slug, region, giveUrl }) => (
                <li key={slug}>
                  <a href={giveUrl}>
                    <strong>{name}
                      {slug === "london" && <small>Stripe</small>}
                      {slug === "dallas" && <small>Subsplash</small>}
                      {slug === "ikeja" && <small>Bank details</small>}
                    </strong>
                    <span>{region}</span>
                    <ArrowUpRight size={19} aria-hidden="true" />
                  </a>
                </li>
              ))}
            </ul>
            <Link className="kw-text-link" href="/locations#more-churches">
              Find another church <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </section>
        </div>
      </div>
    </SiteFrame>
  );
}
