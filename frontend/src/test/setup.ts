import { configure } from "@testing-library/react";

// Runs before every test file (vite.config.ts). A slow or busy machine, such as the CI
// server, may need more than the usual second to show something. A test that passes never
// waits this long.
configure({ asyncUtilTimeout: 5000 });
