# Adding a KingsWord church page

Use Port Harcourt as the example for a full church page. Use each church’s own approved information and images. Keep the current directory entry until the new page is ready to publish.

## Gather the details

- Ask the local team to confirm the public name, city, venue, street address, contact details, service times and time zone.
- Collect welcome text, a local introduction, leadership information, ministry details and photos approved for the public website.
- Confirm where people join a live service and which videos are recordings. Have the church verify any giving destination separately. Leave giving unset until it is ready.

## Set up the page

1. In `src/lib/locations.ts`, add an entry to `LOCATIONS` using a unique slug. Keep the existing directory slug when promoting a church. Remove the corresponding entry in `src/lib/location-directory.ts` in the same change so the directory and globe show it once. Preserve any legacy links.
2. In `src/lib/location-media.ts`, add the matching `LOCATION_MEDIA` entry using Port Harcourt as the example. Set coordinates in longitude, latitude order. Set the local accent, headline, welcome text, hero and photos. The first element in `photos` also appears on the welcome and About pages. Keep that list compact for the globe.
3. Place the approved images in `public/media/<slug>/`. For a scrolling album, set `gallery` to the ordered list of images with unique paths, accessible alt text and source credits. Supply at least four to enable desktop scrolling. Omit `gallery` to keep the small grid. Gallery entries have no visible captions.
4. Set `watchUrl` and `liveServiceLabel` together for a verified live stream. Use `audioSermon` for a separate sermon archive with a Scripture reference and verse, or `videos` for recorded videos. Set `watchTitle` and `watchIntro` for the recordings section. Review local leadership and children's ministry text in `src/components/location-site.tsx`. Keep Chicago staff tools and member forms restricted to Chicago.

## Review before launch

Run `npm run typecheck`, `npm test` and `node scripts/build-pages-review.mjs`. Check the preview on a phone and a desktop. Visit the page from the globe and directory, try directions and contact links, and check the live broadcast link, gallery arrows, pause control and keyboard navigation. Verify giving destinations with the local team without placing test payments. Confirm the local team has approved the page before changing any domains or retiring an older site.
