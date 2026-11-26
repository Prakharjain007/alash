/**
 * A line of guidance for couples who don't know how many photos to pick. With a package limit, it
 * puts the number in context; without one, it gives the usual ranges for an Indian wedding album.
 */
export function pickingHint(limit: number | null | undefined): string {
  if (limit) {
    return `Your package allows ${limit} photos. Pick your favourites first, then trim near-duplicates.`;
  }
  return "A printed album usually uses 60 to 120 photos, and 30 to 60 is plenty for retouching.";
}
