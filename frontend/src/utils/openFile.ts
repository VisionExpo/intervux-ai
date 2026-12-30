import { API_BASE_URL } from "../hooks/authFetch";

/** Show a file that needs the signed-in user's token in a new tab. Call it from a click. */
export async function openFile(path: string): Promise<void> {
  // Opened before the download, or the browser would block it as a pop-up.
  const preview = window.open("about:blank", "_blank");
  if (!preview) throw new Error("Your browser blocked the new tab. Allow pop-ups for this site and try again.");
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      headers: { Authorization: `Bearer ${localStorage.getItem("auth_token")}` },
    });
    if (!response.ok) throw new Error("Could not open the file.");
    const url = URL.createObjectURL(await response.blob());
    preview.location.href = url;
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (err) {
    preview.close();
    throw err;
  }
}
