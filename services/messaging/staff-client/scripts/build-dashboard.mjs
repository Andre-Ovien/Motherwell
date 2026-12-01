import { build } from "esbuild";
import { mkdir, copyFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const root = new URL("../", import.meta.url);
const output = new URL("../../../backend/staff_dashboard/static/staff_dashboard/messaging/", root);
await mkdir(new URL("pkg/", output), { recursive: true });
await build({ entryPoints: [fileURLToPath(new URL("src/dashboard.ts", root))], outfile: fileURLToPath(new URL("dashboard.js", output)), bundle: true, format: "esm", platform: "browser", target: ["es2022"], sourcemap: false, logLevel: "warning", legalComments: "linked" });
await copyFile(new URL("node_modules/@matrix-org/matrix-sdk-crypto-wasm/pkg/matrix_sdk_crypto_wasm_bg.wasm", root), new URL("pkg/matrix_sdk_crypto_wasm_bg.wasm", output));
await copyFile(new URL("node_modules/@matrix-org/matrix-sdk-crypto-wasm/LICENSE", root), new URL("MATRIX-SDK-LICENSE.txt", output));
process.stdout.write("Self-hosted encrypted dashboard endpoint assets built.\n");
