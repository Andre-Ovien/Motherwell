import { build } from "esbuild";
import { mkdir, copyFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
const root = new URL("../", import.meta.url),
  dist = new URL("dist/", root);
await mkdir(new URL("pkg/", dist), { recursive: true });
await build({
  entryPoints: [fileURLToPath(new URL("src/browser.ts", root))],
  outfile: fileURLToPath(new URL("browser.js", dist)),
  bundle: true,
  format: "esm",
  platform: "browser",
  target: ["es2022"],
  sourcemap: false,
  logLevel: "warning",
  legalComments: "linked",
});
for (const file of ["index.html", "app.css"])
  await copyFile(new URL(`public/${file}`, root), new URL(file, dist));
await copyFile(
  new URL(
    "node_modules/@matrix-org/matrix-sdk-crypto-wasm/pkg/matrix_sdk_crypto_wasm_bg.wasm",
    root,
  ),
  new URL("pkg/matrix_sdk_crypto_wasm_bg.wasm", dist),
);
await copyFile(
  new URL("node_modules/@matrix-org/matrix-sdk-crypto-wasm/LICENSE", root),
  new URL("MATRIX-SDK-LICENSE.txt", dist),
);
await writeFile(
  new URL("build-info.json", dist),
  JSON.stringify({
    client: "MotherWell encrypted care utility",
    protocol: "matrix-olm-megolm",
    publicHosting: false,
  }),
);
process.stdout.write("Local encrypted care-client assets are ready.\n");
