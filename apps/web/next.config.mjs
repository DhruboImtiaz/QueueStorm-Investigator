const api = (process.env.QUEUE_API_URL || "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);
export default {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: api + "/v1/:path*" }];
  },
};
