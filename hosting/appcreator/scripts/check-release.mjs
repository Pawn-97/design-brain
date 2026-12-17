// App Creator build step: verifies the generated release.ts before the service is packaged.
// release.ts is written by hosting/build-release.py; a broken or stale file must fail the build
// instead of publishing a marketplace whose sha256 does not match its archive.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const text = readFileSync(new URL("../release.ts", import.meta.url), "utf8");
const constant = (name) => {
  const match = text.match(new RegExp(`export const ${name}(?:: [^=]+)? = ("(?:[^"\\\\]|\\\\.)*"|\\{[\\s\\S]*?\\});`));
  if (!match) throw new Error(`release.ts has no ${name}`);
  return JSON.parse(match[1]);
};

const version = constant("VERSION");
const archiveFile = constant("ARCHIVE_FILE");
const sha256 = constant("SHA256");
const archive = Buffer.from(constant("ARCHIVE_BASE64"), "base64");
const codexGit = constant("CODEX_GIT_BASE64");

const fail = (message) => {
  console.error(`check-release: ${message}`);
  process.exit(1);
};
if (!/^\d+\.\d+\.\d+$/.test(version)) fail(`invalid VERSION ${version}`);
if (archiveFile !== `design-brain-${version}.zip`) fail(`ARCHIVE_FILE ${archiveFile} does not match VERSION ${version}`);
if (archive.subarray(0, 4).toString("binary") !== "PK\x03\x04") fail("archive is not a zip file");
const actual = createHash("sha256").update(archive).digest("hex");
if (actual !== sha256) fail(`archive sha256 ${actual} does not match SHA256 ${sha256}`);
for (const path of ["HEAD", "info/refs", "objects/info/packs"]) {
  if (!codexGit[path]) fail(`Codex git repository is missing ${path}`);
}
if (!Object.keys(codexGit).some((path) => path.startsWith("objects/pack/") && path.endsWith(".pack"))) {
  fail("Codex git repository has no pack file");
}
console.log(`check-release: design-brain ${version}, ${archive.length} bytes, sha256 ${sha256}, ${Object.keys(codexGit).length} Codex git files`);
