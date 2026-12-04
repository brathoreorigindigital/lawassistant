const rawBaseUrl = import.meta.env.VITE_API_BASE_URL;
const API_BASE_URL = typeof rawBaseUrl === "string" ? rawBaseUrl.trim() : "";

export async function postJson(path, payload, timeoutMs = 30000) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    const contentType = response.headers.get("content-type") || "";
    const isJson = contentType.includes("application/json");
    const textBody = isJson ? "" : await response.text().catch(() => "");

    // Databricks auth redirects can return HTML login content with 200 status.
    if (!isJson) {
      const looksLikeHtml = textBody.toLowerCase().includes("<html") || textBody.toLowerCase().includes("databricks");
      if (looksLikeHtml) {
        throw new Error("Session/auth required. Sign in to Databricks in this browser, then refresh and try again.");
      }
      throw new Error("Backend returned a non-JSON response. Check app logs and server configuration.");
    }

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      const message = data?.detail || `Request failed with status ${response.status}`;
      throw new Error(message);
    }

    return data;
  } finally {
    clearTimeout(timeoutId);
  }
}