/* Ways to reach a customer, shared by the phone list, the desk preview and
   the Kundenakte. */

/** "Hafenstraße 12, 4020 Linz" */
export const addressLine = (c) => [c?.address, [c?.postal_code, c?.city].filter(Boolean).join(' ')]
  .filter(Boolean).join(', ');

/** Route in Google Maps, or undefined when there is no address at all. */
export const mapsHref = (c) => {
  const parts = [c?.address, c?.postal_code, c?.city].filter(Boolean);
  return parts.length
    ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(parts.join(' '))}`
    : undefined;
};

/* Postcodes with letters or a dash; everywhere else the number pad is right. */
const PLZ_TEXT = new Set(['GB', 'IE', 'MT', 'NL', 'PL', 'PT']);
export const plzMode = (country) => (PLZ_TEXT.has(country) ? 'text' : 'numeric');
