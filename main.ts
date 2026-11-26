// news-image-20261125 v2 (END OF DAY edition) — main.ts.
// Runs on Node 22 with the standard library only. The entry image ships
// vendored next to this file as entry.png; this program copies it into
// the output directory. It reads no network and uses no randomness, so
// repeated runs produce byte-identical output.

import { copyFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";

const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
mkdirSync(outDir, { recursive: true });
copyFileSync(new URL("./entry.png", import.meta.url), join(outDir, "entry.png"));
