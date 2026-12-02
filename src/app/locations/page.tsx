import { CinematicLocationsPage } from "@/components/location-site";
import { getPublicContext } from "@/lib/public-context";

export const metadata = { title: "Our locations", description: "Find KingsWord churches across Canada, Nigeria, the United Kingdom and the United States." };

export default async function Page() {
  return <CinematicLocationsPage context={await getPublicContext()} />;
}
