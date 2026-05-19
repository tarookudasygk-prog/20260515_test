// Proxy for NASA JPL SSD/CNEOS Close Approach Data (CAD) API
// Docs: https://ssd-api.jpl.nasa.gov/doc/cad.html
//
// The JPL SSD API itself does not require an API key, but we forward
// a key from the NASA_API_KEY env variable if provided, to keep parity
// with other api.nasa.gov endpoints and to make rate limits more generous
// in case the user later swaps in an api.nasa.gov endpoint.

const SSD_CAD_URL = "https://ssd-api.jpl.nasa.gov/cad.api";

const ALLOWED_PARAMS = new Set([
  "date-min",
  "date-max",
  "dist-min",
  "dist-max",
  "min-dist-min",
  "min-dist-max",
  "h-min",
  "h-max",
  "v-inf-min",
  "v-inf-max",
  "v-rel-min",
  "v-rel-max",
  "class",
  "pha",
  "nea",
  "comet",
  "neo",
  "kind",
  "spk",
  "des",
  "body",
  "sort",
  "limit",
  "fullname",
]);

export default async function handler(req, res) {
  const url = new URL(SSD_CAD_URL);

  // Sensible defaults: next 30 days, sorted by date ascending,
  // within 0.05 AU (~7.5M km) of Earth, limited to 50 rows.
  const defaults = {
    "date-min": "now",
    "date-max": "+30",
    "dist-max": "0.05",
    sort: "date",
    limit: "50",
  };

  for (const [k, v] of Object.entries(defaults)) {
    url.searchParams.set(k, v);
  }

  // Forward whitelisted query params from the caller, overriding defaults.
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
    res.setHeader("Cache-Control", "s-maxage=300, stale-while-revalidate=600");
    res.status(upstream.status).send(body);
  } catch (err) {
    res.status(502).json({
      error: "Failed to reach JPL SSD API",
      detail: String(err && err.message ? err.message : err),
    });
  }
}
