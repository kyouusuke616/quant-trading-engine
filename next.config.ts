import createNextIntlPlugin from "next-intl/plugin";
import type { NextConfig } from "next";

const config: NextConfig = {
  // Em desenvolvimento, /api/* vai para o servidor Python local (`make panel`, porta 8000).
  // Em produção, a Vercel serve api/*.py diretamente.
  async rewrites() {
    return process.env.NODE_ENV === "development"
      ? [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" }]
      : [];
  },
};
export default createNextIntlPlugin("./i18n/request.ts")(config);
