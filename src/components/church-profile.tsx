import Link from "next/link";
import { ArrowLeft, ArrowUpRight, Clock3, Mail, MapPin, Phone } from "lucide-react";
import type { DirectoryLocation } from "@/lib/location-directory";
import { mapHref, phoneHref } from "@/lib/locations";
import { SiteFrame } from "@/components/location-site";
import "./church-finder.css";

export function ChurchProfile({ church }: { church: DirectoryLocation }) {
  const { address, area, phone, email, region, sunday } = church;
  const contact = email ?? "admin@kingsword.org";
  return (
    <SiteFrame context={{ basePath: "", customDomain: false }}>
      <div className="kw-shell kw-church-profile">
        <Link href={`/locations#church-${church.slug}`} className="kw-text-link">
          <ArrowLeft size={17} aria-hidden="true" /> All churches
        </Link>
        <p className="kw-kicker">{region}</p>
        <h1>{church.church}</h1>
        <div id="visit" className="kw-church-visit">
          <section>
            <h2><MapPin size={24} aria-hidden="true" /> Where we meet</h2>
            <p>{address ?? area}</p>
            {address ? (
              <a href={mapHref(address)} className="kw-button kw-button-light">
                Get directions <ArrowUpRight size={17} aria-hidden="true" />
              </a>
            ) : <p>Contact the ministry office for the current meeting address.</p>}
          </section>
          <section>
            <h2><Clock3 size={24} aria-hidden="true" /> Plan a visit</h2>
            {sunday ? (
              <p>Join us on Sunday at <strong>{sunday}</strong> local time.</p>
            ) : (
              <p>{phone ? "Call the church" : "Email the ministry office"} to confirm this Sunday’s service time.</p>
            )}
            {phone && <a href={phoneHref(phone)} className="kw-text-link"><Phone size={17} /> {phone}</a>}
            {(email || !phone) && (
              <a className="kw-text-link" href={`mailto:${contact}?subject=${encodeURIComponent("Visiting " + church.church)}`}>
                <Mail size={17} aria-hidden="true" /> {contact}
              </a>
            )}
          </section>
        </div>
      </div>
    </SiteFrame>
  );
}
