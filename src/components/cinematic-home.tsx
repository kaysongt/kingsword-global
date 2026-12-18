import Image from "next/image";
import Link from "next/link";
import { ArrowDown, ArrowUpRight } from "lucide-react";
import { LocationGlobe, type GlobeLocation } from "@/components/location-globe";
import { PublicNav } from "@/components/public-nav";
import { SiteFooter } from "@/components/site-footer";
import { GrowOnTheGo } from "@/components/global-ministry";
import { Reveal } from "@/components/reveal";
import { ChurchVideos } from "@/components/church-videos";
import { DIRECTORY_LOCATIONS } from "@/lib/location-directory";
import { LOCATION_MEDIA } from "@/lib/location-media";
import { LOCATIONS, NETWORK, locationHref, type PublicContext } from "@/lib/locations";

export function CinematicDirectory() {
  return (
    <div className="kw-location-grid">
      {LOCATIONS.map((location) => {
        const media = LOCATION_MEDIA[location.slug];
        return (
          <Link
            href={locationHref(location)}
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

export function CinematicHome({ context }: { context: PublicContext }) {
  const locations: GlobeLocation[] = LOCATIONS.map((location) => {
    const media = LOCATION_MEDIA[location.slug];
    const href = locationHref(location);
    return {
      slug: location.slug, name: location.name, region: location.region,
      href, visitHref: `${href}#visit`, coordinates: media.coordinates,
      headline: media.headline, photos: media.photos,
    };
  });
  for (const location of DIRECTORY_LOCATIONS) {
    const href = locationHref(location);
    locations.push({
      slug: location.slug, name: location.name, region: location.region,
      href, visitHref: href, coordinates: location.coordinates,
      headline: location.church === location.name ? location.area : `${location.church} · ${location.area}`, photos: [],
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
            <CinematicDirectory />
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
