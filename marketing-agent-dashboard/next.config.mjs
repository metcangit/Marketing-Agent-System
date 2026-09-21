/** @type {import('next').NextConfig} */
const nextConfig = {
  async redirects() {
    return [
      {
        source: "/",
        destination: "/approvals",
        permanent: false,
      },
    ];
  },
};

export default nextConfig;
