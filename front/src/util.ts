export const formatDateTime = (dateTime: Date) => dateTime.toLocaleString();

/** タグ別の作品一覧のパスを返す。タグ名には `/` や `?` などの記号も使われる */
export const taggedArtworksPath = (tagName: string): string =>
  `/tagged_artworks/${encodeURIComponent(tagName)}`;
