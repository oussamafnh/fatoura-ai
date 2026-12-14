"use client";

import { MotionConfig } from "motion/react";
import { HealthProvider } from "./health";
import { ScanProvider } from "./scan/scan-provider";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <MotionConfig reducedMotion="user">
      <HealthProvider>
        <ScanProvider>{children}</ScanProvider>
      </HealthProvider>
    </MotionConfig>
  );
}
