import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Keep date formatting assertions deterministic.
process.env.TZ = "UTC";

afterEach(() => {
  cleanup();
});
