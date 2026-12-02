import { NETWORK } from "@/lib/locations";

type DirectoryLocation = {
  slug: string;
  name: string;
  region: string;
  coordinates: [number, number];
  church: string;
  area: string;
  url?: string;
};

// The ministry's global directory and leadership list identify these congregations.
// Coordinates are city centres. Venue and service details belong to the linked church.
export const DIRECTORY_LOCATIONS: readonly DirectoryLocation[] = [
  { slug: "leeds", name: "Leeds", region: "United Kingdom", coordinates: [-1.55, 53.8], church: "KingsWord Leeds", area: "Dame Fanny Waterman Community Centre, Leeds LS9 6QJ" },
  { slug: "toronto", name: "Toronto", region: "Canada", coordinates: [-79.38, 43.65], church: "KingsWord Toronto", area: "380 Albion Road, Etobicoke", url: "https://toronto.kingsword.ca/" },
  { slug: "vancouver", name: "Vancouver", region: "Canada", coordinates: [-123.12, 49.28], church: "KingsWord Vancouver", area: "Surrey, British Columbia", url: "https://vancouver.kingsword.ca/" },
  { slug: "maryland", name: "Pasadena, MD", region: "United States", coordinates: [-76.57, 39.11], church: "KingsWord Maryland", area: "107 Mountain Road, Suite G, Pasadena", url: "https://www.kingswordmaryland.org/" },
  { slug: "nottingham", name: "Nottingham", region: "United Kingdom", coordinates: [-1.15, 52.95], church: "KingsWord Nottingham", area: "Calverton Village Hall, Park Road, NG14 6SA" },
  { slug: "birmingham", name: "Birmingham", region: "United Kingdom", coordinates: [-1.9, 52.48], church: "The New Birmingham", area: "Broad Street, Birmingham", url: "https://www.kingsword.org/locations" },
  { slug: "abuja", name: "Abuja", region: "Nigeria", coordinates: [7.4, 9.08], church: "KingsWord Abuja", area: "Utako, Abuja" },
  { slug: "lagos", name: "Lagos", region: "Nigeria", coordinates: [3.42, 6.45], church: "KingsWord Island churches", area: "Oniru-Lekki and Victoria Island" },
  { slug: "ikeja", name: "Ikeja", region: "Nigeria", coordinates: [3.35, 6.6], church: "KingsWord Ikeja", area: "The Charis Centre, Oregun, Lagos", url: "https://www.kingswordikeja.org/" },
  { slug: "ibadan", name: "Ibadan", region: "Nigeria", coordinates: [3.91, 7.38], church: "KingsWord Agodi and KingsWord Apete", area: "Agodi and Apete, Ibadan" },
  { slug: "abeokuta", name: "Abeokuta", region: "Nigeria", coordinates: [3.35, 7.15], church: "KingsWord Abeokuta", area: "KingsWord Drive, Ojere Onikolobo" },
  { slug: "akure", name: "Akure", region: "Nigeria", coordinates: [5.2, 7.25], church: "KingsWord Akure", area: "Ijapo, Akure" },
  { slug: "ile-ife", name: "Ile-Ife", region: "Nigeria", coordinates: [4.56, 7.49], church: "KingsWord Ile-Ife", area: "Ile-Ife, Osun State" },
  { slug: "ijebu-ode", name: "Ijebu-Ode", region: "Nigeria", coordinates: [3.92, 6.82], church: "KingsWord Ijebu-Ode", area: "Ijebu-Ode, Ogun State" },
  { slug: "ikorodu", name: "Ikorodu", region: "Nigeria", coordinates: [3.51, 6.62], church: "KingsWord Ikorodu", area: "Benson, Ikorodu" },
  { slug: "osogbo", name: "Osogbo", region: "Nigeria", coordinates: [4.54, 7.78], church: "KingsWord Osogbo", area: "Osogbo, Osun State", url: "https://www.kingsword.org/about" },
  { slug: "alagbado", name: "Alagbado", region: "Nigeria", coordinates: [3.31, 6.69], church: "KingsWord Alagbado", area: "Alakuko, Lagos" },
  { slug: "alimosho", name: "Alimosho", region: "Nigeria", coordinates: [3.28, 6.58], church: "KingsWord Alimosho", area: "Ikotun, Lagos" },
  { slug: "oko-oba", name: "Oko-Oba", region: "Nigeria", coordinates: [3.32, 6.65], church: "KingsWord Oko-Oba", area: "New Oko-Oba, Lagos" },
  { slug: "awoyaya", name: "Awoyaya", region: "Nigeria", coordinates: [3.74, 6.47], church: "KingsWord Awoyaya", area: "Awoyaya, Lagos State", url: "https://www.kingsword.org/about" },
  { slug: "moro", name: "Moro", region: "Nigeria", coordinates: [4.46, 7.53], church: "The New Moro", area: "Ipetumodu, Ife North, Osun State", url: "https://www.kingsword.org/locations" },
];

export function directorySource(location: DirectoryLocation) {
  return location.url ?? NETWORK.directoryUrl;
}
