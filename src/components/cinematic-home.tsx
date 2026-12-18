import Image from "next/image";
import Link from "next/link";
import { ArrowDown, ArrowUpRight } from "lucide-react";
import { LocationGlobe, type GlobeLocation } from "@/components/location-globe";
import { PublicNav } from "@/components/public-nav";
import { SiteFooter } from "@/components/site-footer";
import { GrowOnTheGo } from "@/components/global-ministry";
import { Reveal } from "@/components/reveal";
import { ChurchVideos } from "@/components/church-videos";
import { DIRECTORY_LOCATIONS, directorySource } from "@/lib/location-directory";
import { LOCATION_MEDIA } from "@/lib/location-media";
import { LOCATIONS, NETWORK, locationHref, mapHref, phoneHref, type PublicContext } from "@/lib/locations";

export function CinematicDirectory({ context }: { context: PublicContext }) {
  return (
    <div className="kw-location-grid">
      {LOCATIONS.map((location) => {
        const media = LOCATION_MEDIA[location.slug];
        return (
          <Link
            href={locationHref(location, context.customDomain)}
            id={`church-${location.slug}`}
            className={`kw-location-card card-${location.slug}`}
            key={location.slug}
          >
            <Image
              src={media.hero.src}
              alt={media.hero.alt}
              fill
              sizes="(max-width: 700px) 90vw, (max-width: 1000px) 45vw, 50vw"
            />
            <div className="kw-card-top">
              <span>{location.region}</span>
            </div>
            <div className="kw-card-bottom">
              <p>{media.headline}</p>
              <h3>{location.name}</h3>
              <span className="kw-round-arrow">
                <ArrowUpRight size={24} />
              </span>
            </div>
          </Link>
        );
      })}
    </div>
  );
}

export function ChurchDirectoryList() {
  const regions = [...new Set(DIRECTORY_LOCATIONS.map((location) => location.region))];
  return (
    <section id="more-churches" className="kw-section kw-directory-list">
      <div className="kw-shell">
        <h2>More churches by country</h2>
        {regions.map((region) => (
          <section key={region} className="kw-directory-country" aria-label={region}>
            <h3>{region}</h3>
            <ul>
              {DIRECTORY_LOCATIONS.filter((location) => location.region === region)
                .sort((a, b) => a.name.localeCompare(b.name, "en"))
                .map((location) => (
                  <li key={location.slug} id={`church-${location.slug}`}>
                    <h4 id={location.slug === "lekki" ? "church-lagos" : undefined}>{location.name}</h4>
                    <p>{location.church}</p>
                    <p>{location.address ?? location.area}</p>
                    <div className="kw-directory-actions">
                      {location.phone && (
                        <a className="kw-text-link" href={phoneHref(location.phone)}>{location.phone}</a>
                      )}
                      <a className="kw-text-link" href={directorySource(location)}>
                        Church information <ArrowUpRight size={15} />
                      </a>
                      <a className="kw-text-link" href={mapHref(location.address ?? `${location.church.startsWith("The New") ? "The New" : "KingsWord"} ${location.name}, ${location.region}`)}>
                        Find on map <ArrowUpRight size={15} />
                      </a>
                    </div>
                  </li>
                ))}
            </ul>
          </section>
        ))}
      </div>
    </section>
  );
}

export function CinematicHome({ context }: { context: PublicContext }) {
  const locations: GlobeLocation[] = LOCATIONS.map((location) => {
    const media = LOCATION_MEDIA[location.slug];
    const href = locationHref(location, context.customDomain);
    return {
      slug: location.slug, name: location.name, region: location.region,
      href, visitHref: `${href}#visit`, coordinates: media.coordinates,
      headline: media.headline, photos: media.photos,
    };
  });
  for (const location of DIRECTORY_LOCATIONS) {
    const href = `/locations#church-${location.slug}`;
    locations.push({
      slug: location.slug, name: location.name, region: location.region,
      href, visitHref: href, coordinates: location.coordinates,
      headline: `${location.church} · ${location.area}`, photos: [],
    });
  }
  const firstCities = ["chicago", "leeds", "toronto", "calgary", "port-harcourt"];
  const order = new Map(firstCities.map((slug, index) => [slug, index]));
  locations.sort((a, b) => (order.get(a.slug) ?? firstCities.length) - (order.get(b.slug) ?? firstCities.length));
  return (
    <div className="kw-site">
      <PublicNav context={context} />
      <main id="main-content">
        <div className="kw-home-hero">
          <div className="kw-shell">
            <LocationGlobe locations={locations} />
          </div>
        </div>
        <section className="kw-statement">
          <div className="kw-shell">
            <Reveal>
              <h2>
                Rooted in the Word. <span>Led by the Spirit.</span>
              </h2>
            </Reveal>
            <div className="kw-statement-bottom">
              <p>
                We worship together, learn from Scripture, and help each other put our faith into practice throughout the week.
              </p>
              <div className="kw-story-links">
                <Link className="kw-text-link" href="/about">
                  Discover our story <ArrowUpRight size={17} />
                </Link>
                <Link className="kw-text-link" href="/about#creed">
                  Our creed <ArrowUpRight size={17} />
                </Link>
              </div>
            </div>
          </div>
        </section>
        <section id="our-locations" className="kw-section">
          <div className="kw-shell">
            <div className="kw-section-heading">
              <div>
                <h2>
                  Find your <em>church.</em>
                </h2>
              </div>
              <p>
                Take a look inside our churches, find service times and make
                plans for your first Sunday. <ArrowDown size={20} />
              </p>
            </div>
            <CinematicDirectory context={context} />
            <Link className="kw-text-link kw-directory-link" href="/locations#more-churches">
              Browse all locations <ArrowUpRight size={17} />
            </Link>
          </div>
        </section>
        <section className="kw-photo-statement">
          <Image
            src="/media/nigeria-prayer.jpg"
            alt="Worshippers praying at KingsWord Ikeja, Lagos"
            fill
            sizes="100vw"
          />
          <div className="kw-shell">
            <p className="kw-kicker">IN THE ROOM · KingsWord IKEJA</p>
            <h2>
              This is what
              <br />
              <em>faith sounds like.</em>
            </h2>
            <Link href="#watch" className="kw-button kw-button-light">
              Listen to our worship <ArrowUpRight size={18} />
            </Link>
          </div>
        </section>
        <section id="watch" className="kw-section kw-watch">
          <div className="kw-shell">
            <div className="kw-section-heading">
              <div>
                <h2>
                  Teaching and <em>worship.</em>
                </h2>
              </div>
              <p>
                Watch a message or join in worship from home.
              </p>
            </div>
            <ChurchVideos
              videos={[
                LOCATION_MEDIA.chicago.videos[0],
                LOCATION_MEDIA.london.videos[1],
              ]}
            />
            <div className="kw-listen-more">
              <a className="kw-text-link" href={NETWORK.watchUrl}>
                Browse sermons <ArrowUpRight size={17} />
              </a>
              <a className="kw-text-link" href={NETWORK.youtubeUrl}>
                Watch on YouTube <ArrowUpRight size={17} />
              </a>
              <a className="kw-text-link" href={NETWORK.podcastUrl}>
                KingsWord Everywhere podcast <ArrowUpRight size={17} />
              </a>
            </div>
          </div>
        </section>
        <GrowOnTheGo />
      </main>
      <SiteFooter context={context} />
    </div>
  );
}
