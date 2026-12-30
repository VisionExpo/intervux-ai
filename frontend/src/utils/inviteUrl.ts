/** Full address of an invite link. The app uses hash routes, so the path goes after "#". */
export function inviteUrl(path: string): string {
  return `${window.location.origin}${window.location.pathname}#${path}`;
}
