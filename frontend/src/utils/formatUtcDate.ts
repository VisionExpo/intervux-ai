/** The API sends UTC times without a zone; show them in the viewer's own. */
export function formatUtcDate(value: string): string {
  const hasZone = /(Z|[+-]\d\d:\d\d)$/.test(value);
  return new Date(hasZone ? value : `${value}Z`).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
