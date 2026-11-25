# Figma

Design Brain reads designs from Figma through the `figma` MCP server bundled with this plugin. High-fidelity prototypes are built with ZoomKit (`<plugin>/shared/zoomkit.md`), which needs no Figma access or token.

| Use | Connection | Setup | Used by |
|---|---|---|---|
| Read a design | The `figma` MCP server bundled with this plugin | Sign in to Figma the first time it is used | Design review and content review of a Figma link |
| Read comment threads | The same remote server's `get_comments` tool | Sign in and have access to the linked file | Review feedback, on request |

## Read a design

The bundled `figma` server reads frames from a Figma link: the screen, the layers, and the text. If its tools are missing, ask the designer to restart the session; if it asks for sign-in, they sign in to Figma in the browser window it opens. Without it, ask for a screenshot instead.

## Read unresolved comments

Use `get_comments` in the bundled remote Figma connection. The [Figma MCP tool guide](https://developers.figma.com/docs/figma-mcp-server/tools-and-prompts/#get_comments) lists the supported file types and filters.

Use only the file keys under `figma_assets` from `workbench.py feedback --requirement <ID>` (see `review-feedback.md` in this folder). For each distinct nonempty `file_key`, call with `resolved: false`, `rootOnly: true`, and `limit: 50`. Pass the returned `nextCursor` as `cursor` until there are no more pages. Read the whole attached file even if its saved link points to a layer, unless the designer explicitly asks for a narrower read. If context is needed, read replies with `threadId` for that root, then summarize the thread once. Include only roots with no `resolvedAt`; use each root's `id` and `url` for the local record. An image-only or otherwise unclear thread can be summarized as a request to inspect the linked thread.

Report skipped links or reads that fail, including partial reads. If `get_comments` is unavailable, tell the designer to enable the bundled remote Figma connection and sign in. An access error for one file does not establish that other attached files are unavailable. Sync reads only. A local outcome leaves the Figma thread as it is.
