# Archify SVG engine

Design Brain uses the layout code from [Archify 3.3.5](https://github.com/tt-a1i/archify/tree/3383334ae2d443457af080e4f611e94c26cf12a6/archify).
The adjacent LICENSE, LICENSE-MIT, NOTICE and THIRD_PARTY_NOTICES.md are preserved from that distribution.

## Runtime

Use the public adapter in `../../map-engine.mjs` on Node.js 18 or later. The checked-in bundle has no npm dependencies at runtime. Designers do not need an Archify installation.

`renderMapFigure(diagram, {locale})` takes a native workflow, dataflow, lifecycle, tree, sequence or timeline object. The adapter supplies the output name in memory and returns `{svg, diagnostics}`. The caller supplies the localized labels and passes the document locale as a language tag. Check diagnostics for missing translations. Invalid diagrams throw an error. Callers should inspect `error.archifyDiagnostics` where present.

Use the SVG as layout input for a Design Brain template. It includes semantic node IDs and geometry. Archify scopes some SVG definition IDs to a single diagram. Isolate those IDs when using multiple diagrams on a page. Schema and layout checks do not verify product facts, browser layout or accessibility.

## Modifications

The maintainer build exposes the lifecycle compiler, removes CLI entry points, bundles catalogs and restricts the adapter to six renderers. It excludes the brand catalog, standalone viewer, HTML checks and update tooling. HTML repair probes are disabled. External references are rejected at the adapter boundary. Keep source links and job previews in Design Brain.

## Rebuild

Use a system with Node.js, unzip and esbuild 0.25.11. From the repository root, use the [pinned archive](https://raw.githubusercontent.com/tt-a1i/archify/3383334ae2d443457af080e4f611e94c26cf12a6/archify.zip). The builder checks its SHA-256 before extraction. It stages all transformations in memory and regenerates the bundle and upstream notices.

```sh
node tools/build-archify.mjs /path/to/archify.zip
node design-brain/scripts/map-engine.test.mjs
python3 design-brain/scripts/check.py
```

For an upgrade, review the archive and notices, update the commit and digest, and repeat the checks. The normal Codex build copies this directory as part of scripts.
