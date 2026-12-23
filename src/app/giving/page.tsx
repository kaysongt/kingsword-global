import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, Globe2, Landmark } from "lucide-react";
import { SiteFrame } from "@/components/location-site";
import { ChurchGiving } from "@/components/church-giving";
import { GivingDetails } from "@/components/giving-details";
import { GLOBAL_MISSIONS } from "@/lib/giving-details";
import { hasGiving, LOCATIONS } from "@/lib/locations";
import { getPublicContext } from "@/lib/public-context";
import "./giving.css";

export const metadata = {
  title: "Give",
  description: "Give to your local KingsWord church or support missions and church planting around the world.",
};

export default async function GivingPage() {
  const { customDomain } = await getPublicContext();
  const churches = LOCATIONS.filter(hasGiving)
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
              <h2>Global Missions</h2>
              <p>Help KingsWord plant new churches and bring the gospel to more communities around the world.</p>
              <GivingDetails className="kw-button" content={GLOBAL_MISSIONS}>
                Give to Global Missions <Landmark size={18} aria-hidden="true" />
              </GivingDetails>
            </div>
          </section>
          <section className="kw-giving-local">
            <h2>Your local church</h2>
            <p>Select your church to open its giving options.</p>
            <ul>
              {churches.map((church) => (
                <li key={church.slug}>
                  <ChurchGiving location={church}>
                    <strong>
                      {church.name}{" "}
                      {church.slug === "london" && <small>Stripe</small>}
                      {church.slug === "dallas" && <small>Subsplash</small>}
                      {church.bankTransfer && <small>Bank details</small>}
                    </strong>
                    <span>{church.region}</span>
                    {church.bankTransfer
                      ? <Landmark size={19} aria-hidden="true" />
                      : <ArrowUpRight size={19} aria-hidden="true" />}
                  </ChurchGiving>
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
