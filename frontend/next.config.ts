import type { NextConfig } from "next";

const config: NextConfig = {
  agentRules: false,
  experimental: { agentUpgrade: false },
  // Email confirmation and password recovery pass sensitive arguments to server functions.
  logging: { serverFunctions: false },
};

export default config;
