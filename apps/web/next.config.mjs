const api = (process.env.QUEUE_API_URL || "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

if (process.env.NETLIFY === "true") {
  // Prevent a hosted build from silently forwarding bearer tokens to a dev server.
  if (
    !/^https:\/\/[a-z0-9-]+(?:\.[a-z0-9-]+)+$/i.test(api) ||
    /(?:\.localhost|\.local|\.internal|\.\d+)$/i.test(api)
  )
    throw new Error(
      "Set QUEUE_API_URL to the public HTTPS origin of the QueueStorm API.",
    );
  if (
    !/^https:\/\/[a-z0-9-]+\.supabase\.co\/?$/.test(
      process.env.NEXT_PUBLIC_SUPABASE_URL || "",
    )
  )
    throw new Error(
      "Set NEXT_PUBLIC_SUPABASE_URL to the Supabase project URL.",
    );
  if (
    !/^sb_publishable_[a-zA-Z0-9_-]+$/.test(
      process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY || "",
    )
  )
    throw new Error(
      "Set NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY to a publishable key.",
    );
}

export default {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: api + "/v1/:path*" }];
  },
};
