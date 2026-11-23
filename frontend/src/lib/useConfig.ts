"use client";

import { useEffect, useState } from "react";
import { getConfig } from "./api";
import type { AppConfig } from "./types";

// Until the server answers, assume the safe option: demo mode
const SAFE_DEFAULT: AppConfig = { demo_mode: true, demo_questions: [] };

/** The installation's settings from GET /config. */
export function useConfig(): AppConfig {
  const [config, setConfig] = useState<AppConfig>(SAFE_DEFAULT);

  useEffect(() => {
    getConfig().then(setConfig).catch(() => setConfig(SAFE_DEFAULT));
  }, []);

  return config;
}
