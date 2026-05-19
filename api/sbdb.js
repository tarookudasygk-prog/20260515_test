// Proxy for NASA JPL SSD Small-Body Database Lookup (SBDB) API
// Docs: https://ssd-api.jpl.nasa.gov/doc/sbdb.html

const SBDB_URL = "https://ssd-api.jpl.nasa.gov/sbdb.api";

const ALLOWED_PARAMS = new Set([
  "sstr",
  "spk",
  "des",
  "full-prec",
  "soln-epoch",
  "cov",
  "phys-par",
  "close-approach",
  "ca-data",
  "ca-time",
  "ca-tunc",
  "ca-body",
  "discovery",
  "radar",
  "vi",
  "alt-des",
  "alt-spk",
  "alt-orbits",
]);

export default async function handler(req, res) {
  const sstr = (req.query && (req.query.sstr || req.query.q)) || "";
  if (!sstr || String(sstr).trim() === "") {
    return res.status(400).json({
      error: "Missing required query param: sstr (small-body search string)",
      example: "/api/sbdb?sstr=Apophis",
    });
  }

  const url = new URL(SBDB_URL);
  url.searchParams.set("sstr", String(sstr));
  url.searchParams.set("phys-par", "true");

  for (const [k, v] of Object.entries(req.query || {})) {
    if (ALLOWED_PARAMS.has(k) && v != null && v !== "") {
      url.searchParams.set(k, String(v));
    }
  }

  const apiKey = process.env.NASA_API_KEY;
  if (apiKey) {
    url.searchParams.set("api_key", apiKey);
  }

  try {
    const upstream = await fetch(url.toString(), {
      headers: { Accept: "application/json" },
    });
    const body = await upstream.text();
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    res.setHeader("Cache-Control", "s-maxage=600, stale-while-revalidate=1800");
    res.status(upstream.status).send(body);
  } catch (err) {
    res.status(502).json({
      error: "Failed to reach JPL SSD API",
      detail: String(err && err.message ? err.message : err),
    });
  }
}
