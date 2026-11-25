# Zoom Technical Library

The only source of product facts is the Zoom Technical Library (`https://library.zoom.com`). It is written mostly for IT administrators (Bluepapers, Field Guides, Explainers, Expert Insights) and often leaves out end-user interface details; if you can't find it, it is "unconfirmed".

## How to look things up

Prefer the tools of the `zoom-technical-library` MCP server (bundled with this plugin):

- `askQuestion`: ask directly and get an answer with source links. Use it for most questions; put what you are designing in `goal`.
- `searchDocumentation`: find pages by keyword.
- `getPage`: read a page's full text. Use it when you need the exact wording.

Without MCP, use HTTP:

- Site index: `https://library.zoom.com/llms.txt`
- A page's text: the page URL plus `.md`
- Ask: `https://library.zoom.com/start-here/readme.md?ask=<question>`

`sendFeedback` sends content to Zoom's documentation team. Use it only when the user explicitly asks.

## Citing

- Cite only `library.zoom.com` pages. The Sources list at the end of an answer often mixes in developer docs and unrelated pages; don't copy it.
- Give each conclusion a specific page that supports it. If the answer's wording differs from the page, or you are unsure, read the page with `getPage`.
- If nothing is found, write "not found" and list the pages you checked. Don't fill in from general knowledge.

## Product maps

`product-packs/<slug>/index.md` in the designer's workspace is one product's table of contents in the Technical Library: page links plus one-sentence summaries, following the site's document → chapter hierarchy. Start from the map to find entry pages, then read the pages as above. `<slug>` is the product segment of the site URL, e.g. `zoom-workplace/zoom-phone` → `zoom-phone`.

### Building a map

`design-brain` builds a product's map the first time it designs for that product, when `product-packs/<slug>/index.md` doesn't exist yet. Onboarding only records the slug.

Use `https://library.zoom.com/llms.txt` to collect every page under the product's URL prefix. Keep the site's document and chapter hierarchy: one `##` section per document (such as a Bluepaper or Field Guide), indented lists for nested chapters, one linked page and one sentence of summary per line.

Write `product-packs/<slug>/index.md` in the designer's language (`personal/profile.md`): a title naming the product map; a source line with the product home URL, the generation date, and a reminder that the Technical Library is authoritative; then the documents and linked pages. Remove `.md` from page URLs; use the site's titles.

Each summary says what the page covers and why it matters to design. `llms.txt` descriptions can guide you, but read the page before summarizing it. For a large product, dispatch one background agent per document to read pages in parallel; each returns only its document's section, and you assemble the map.

Done when every page for that product in `llms.txt` appears in the map with a summary.

