"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowUpRight, Globe2, Search, X } from "lucide-react";
import { LOCATIONS, locationHref } from "@/lib/locations";
import { DIRECTORY_LOCATIONS, type DirectoryLocation } from "@/lib/location-directory";
import "./church-finder.css";

const directory: Omit<DirectoryLocation, "coordinates">[] = [
  ...LOCATIONS.map(({ slug, name, region, congregations, services }) => ({
    slug, name, region, church: `KingsWord ${name}`,
    address: congregations[0].address, area: "", sunday: services[0]?.time,
  })),
  ...DIRECTORY_LOCATIONS,
].sort((a, b) => a.name.localeCompare(b.name, "en"));

const countries = [...new Set(directory.map(entry => entry.region))].sort();
const normalize = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function ChurchFinder() {
  const [query, setQuery] = useState("");
  const [region, setRegion] = useState("");
  const terms = normalize(query).split(" ");
  const matches = directory.filter(item => {
    const haystack = normalize([item.church, item.region, item.name, item.area, item.address].join(" "));
    return (!region || item.region === region) && terms.every(term => haystack.includes(term));
  });

  return (
    <section id="more-churches" className="kw-finder kw-shell">
      <div className="kw-finder-title">
        <h1>Find your <em>church.</em></h1>
        <Link href="/explore" className="kw-text-link"><Globe2 size={18} /> Explore the globe</Link>
      </div>
      <div role="search" className="kw-finder-tools">
        <label>
          <Search aria-hidden="true" size={20} />
          <input type="search" placeholder="Search by city, church or area" aria-label="Search by city, church or area"
            value={query} onChange={event => setQuery(event.target.value)} />
        </label>
        <select aria-label="Country" value={region} onChange={event => setRegion(event.target.value)}>
          <option value="">All countries</option>
          {countries.map(country => <option key={country} value={country}>{country}</option>)}
        </select>
      </div>
      <div className="kw-finder-summary">
        <p role="status">{matches.length === 1 ? "1 church" : `${matches.length} churches`}</p>
        {(query || region) && (
          <button type="button" onClick={() => { setQuery(""); setRegion(""); }}>
            Clear filters <X size={16} aria-hidden="true" />
          </button>
        )}
      </div>
      {!matches.length && <p>Try another city or clear the filters to see all churches.</p>}
      {countries.map(country => {
        const entries = matches.filter(item => item.region === country);
        if (!entries.length) return null;
        return (
          <section key={country} aria-label={country} className="kw-finder-country">
            <h2>{country}</h2>
            <ul>
              {entries.map(item => (
                <li key={item.slug} id={`church-${item.slug}`}>
                  <Link href={locationHref(item)} prefetch={false} id={item.legacySlug && `church-${item.legacySlug}`}>
                    <h3 id={item.slug === "lekki" ? "church-lagos" : undefined}>
                      {item.church} <ArrowUpRight size={20} aria-hidden="true" />
                    </h3>
                    <p>{item.address ?? item.area}</p>
                    {item.sunday && <span>Sunday · {item.sunday}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </section>
  );
}
