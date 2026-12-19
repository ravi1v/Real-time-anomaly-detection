/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ["three"],
  // static export -> website/out, served together with the API by `python server.py`
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
};
export default nextConfig;
