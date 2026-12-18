import { mkdirSync, copyFileSync } from "node:fs";
mkdirSync("public", { recursive: true });
copyFileSync(
  "node_modules/plotly.js-dist-min/plotly.min.js",
  "public/plotly.min.js",
);
