// Assemble le film en un seul fichier index.html, lisible par double-clic et sans connexion.
import { build } from "esbuild"; import { readFileSync, writeFileSync } from "node:fs"; import { fileURLToPath } from "node:url";
const ici = fileURLToPath(new URL("..", import.meta.url));
const r = await build({ absWorkingDir: ici, entryPoints: ["src/main.js"], bundle: true, minify: true, write: false, outdir: "x", format: "iife", target: "es2022", loader: { ".jpg": "dataurl", ".woff2": "dataurl" }, legalComments: "none" });
const js = r.outputFiles.find((f) => f.path.endsWith(".js")).text.replaceAll("</script", "<\\/script"), css = r.outputFiles.find((f) => f.path.endsWith(".css")).text;
writeFileSync(ici + "index.html", readFileSync(ici + "src/page.html", "utf8").replace("/*CSS*/", () => css).replace("/*JS*/", () => js)); console.log("index.html :", Math.round((js.length + css.length) / 1024), "Ko");
