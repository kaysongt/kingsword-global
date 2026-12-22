export type DirectoryLocation = {
  slug: string;
  legacySlug?: string;
  name: string;
  region: string;
  coordinates: [number, number];
  church: string;
  area: string;
  address?: string;
  phone?: string;
  sunday?: string;
  email?: string;
};

// Coordinates are approximate city centres for the globe. Use the venue for directions.
// KingsWord churches and contacts: https://www.kingsword.org/locations
// Additional churches: https://www.kingsword.org/about
export const DIRECTORY_LOCATIONS: readonly DirectoryLocation[] = [
  {
    slug: "leeds", name: "Leeds", region: "United Kingdom", coordinates: [-1.55, 53.8],
    church: "KingsWord Leeds", area: "Coldcotes Grove, Leeds",
    address: "Dame Fanny Waterman Community Centre, 16 Coldcotes Grove, Leeds LS9 6QJ",
  },
  // https://kingsword.ca/
  {
    slug: "toronto", name: "Toronto", region: "Canada", coordinates: [-79.38, 43.65],
    church: "KingsWord Toronto", area: "Etobicoke, Toronto",
    address: "Hall 2, 380 Albion Road, Etobicoke, Toronto, ON M9W 3P5",
    phone: "+1 647 703 7394", sunday: "9:00 AM",
  },
  // https://www.kingswordmaryland.org/contact
  {
    slug: "maryland", name: "Pasadena, MD", region: "United States", coordinates: [-76.57, 39.11],
    church: "KingsWord Maryland", area: "Pasadena, Maryland",
    address: "107 Mountain Road, Suite G, Pasadena, MD 21122",
    phone: "+1 862 300 7165", sunday: "10:00 AM", email: "admin@kingswordmaryland.org",
  },
  {
    slug: "nottingham", name: "Nottingham", region: "United Kingdom", coordinates: [-1.15, 52.95],
    church: "KingsWord Nottingham", area: "Calverton, Nottingham",
    address: "Calverton Village Hall, William Lee Memorial Park, Park Road, Calverton, Nottingham NG14 6SA",
  },
  {
    slug: "abuja", name: "Abuja", region: "Nigeria", coordinates: [7.4, 9.08],
    church: "KingsWord Abuja", area: "Utako, Abuja",
    address: "3J's Hotel, 31 P.O.W. Mafemi Crescent, Utako, Abuja", phone: "+234 803 802 9673",
  },
  {
    slug: "lekki", name: "Lekki", region: "Nigeria", coordinates: [3.45, 6.43],
    church: "KingsWord Lekki", area: "The Charis Centre, Oniru-Lekki",
    address: "The Charis Centre, 1, Plot 3, Okunde Blue Water Tourism Scheme, Oniru-Lekki",
    phone: "+234 705 189 4593",
  },
  {
    slug: "agodi", legacySlug: "ibadan", name: "Agodi", region: "Nigeria", coordinates: [3.91, 7.38],
    church: "KingsWord Agodi", area: "Agodi, Ibadan",
    address: "Alice Place, opposite UCH Gate 2, Total Garden, Ibadan", phone: "+234 706 204 8038",
  },
  {
    slug: "apete", name: "Apete", region: "Nigeria", coordinates: [3.86, 7.44],
    church: "KingsWord Apete", area: "Apete Awotan, Ibadan",
    address: "Trapezium Building, beside Civil Defence bus stop, Lifeforte Road, Apete Awotan, Ibadan",
    phone: "+234 816 781 8778",
  },
  {
    slug: "abeokuta", name: "Abeokuta", region: "Nigeria", coordinates: [3.35, 7.15],
    church: "KingsWord Abeokuta", area: "Ojere Onikolobo, Abeokuta",
    address: "The Favour Land, KingsWord Drive, off MAPOLY Road, Ojere Onikolobo, Abeokuta",
    phone: "+234 701 440 3422",
  },
  {
    slug: "akure", name: "Akure", region: "Nigeria", coordinates: [5.2, 7.25],
    church: "KingsWord Akure", area: "Ijapo, Akure",
    address: "OSDPC Events Centre, Ijapo First Gate, opposite Ijapo Football Field, Akure",
    phone: "+234 803 499 8980",
  },
  {
    slug: "ile-ife", name: "Ile-Ife", region: "Nigeria", coordinates: [4.56, 7.49],
    church: "KingsWord Ile-Ife", area: "Ile-Ife, Osun State",
    address: "Henry Alex-Duduyemi Memorial College Event Centre, Ile-Ife, Osun State",
    phone: "+234 706 641 5687",
  },
  {
    slug: "ijebu-ode", name: "Ijebu-Ode", region: "Nigeria", coordinates: [3.92, 6.82],
    church: "KingsWord Ijebu-Ode", area: "Ijebu-Ode, Ogun State",
    address: "Ground floor, Cream Building, 1 Moraika, opposite Bankale Estate, Express, Ijebu-Ode",
    phone: "+234 912 189 9674",
  },
  {
    slug: "ikorodu", name: "Ikorodu", region: "Nigeria", coordinates: [3.51, 6.62],
    church: "KingsWord Ikorodu", area: "Benson, Ikorodu",
    address: "Fresh Bite Bakery, behind Sterling Bank, Benson, Ikorodu, Lagos State",
    phone: "+234 706 684 7029",
  },
  {
    slug: "osogbo", name: "Osogbo", region: "Nigeria", coordinates: [4.54, 7.78],
    church: "KingsWord Osogbo", area: "Osogbo, Osun State",
  },
  {
    slug: "alagbado", name: "Alagbado", region: "Nigeria", coordinates: [3.31, 6.69],
    church: "KingsWord Alagbado", area: "Alakuko, Lagos",
    address: "Taynet Event Centre, 139/141 Baale Animashaun Road, Alakuko, Lagos",
    phone: "+234 817 326 7722",
  },
  {
    slug: "alimosho", name: "Alimosho", region: "Nigeria", coordinates: [3.28, 6.58],
    church: "KingsWord Alimosho", area: "Ikotun, Lagos",
    address: "30 Adeoye Fafore Street, George bus stop, Ikotun, Lagos",
    phone: "+234 809 426 2602",
  },
  {
    slug: "oko-oba", name: "Oko-Oba", region: "Nigeria", coordinates: [3.32, 6.65],
    church: "KingsWord Oko-Oba", area: "New Oko-Oba, Lagos",
    address: "Room 22 Event Centre, 18 Abiodun Kuye Street, New Oko-Oba, Lagos",
    phone: "+234 803 812 7588",
  },
  {
    slug: "awoyaya", name: "Awoyaya", region: "Nigeria", coordinates: [3.74, 6.47],
    church: "KingsWord Awoyaya", area: "Abijo, Ibeju-Lekki",
    address: "Treasure Mall, Km 33, Lekki–Epe Expressway, Close to Nipco, Abijo, Ibeju-Lekki, Lagos, Nigeria.",
  },
];
