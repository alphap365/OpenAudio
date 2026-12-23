[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](../developer/architecture.md)

# OpenAudio asset palette &amp; inventory

*Design tokens and generated imagery.*

[Docs](../README.md) › Project › **OpenAudio asset palette &amp; inventory**

---

All documentation imagery shares one palette, derived from the TUI theme in
`src/openaudio/ui/tui/styles.py` (black/white/grey core plus sky, green,
amber, red accents). Light-theme values keep the same hues, darkened for
contrast on light surfaces.

## Tokens

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Token</th>
<th align="center">Dark</th>
<th align="center">Light</th>
<th align="center">Used for</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>bg</code></td>
<td align="center"><code>#0D0D0F</code></td>
<td align="center"><code>#FAF7F1</code></td>
<td align="center">Page/banner background</td>
</tr>
<tr>
<td align="center"><code>card</code></td>
<td align="center"><code>#121214</code></td>
<td align="center"><code>#FFFFFF</code></td>
<td align="center">Cards, diagram boxes, pills</td>
</tr>
<tr>
<td align="center"><code>chrome</code></td>
<td align="center"><code>#17171A</code></td>
<td align="center"><code>#F3EFE7</code></td>
<td align="center">Window chrome</td>
</tr>
<tr>
<td align="center"><code>surface</code></td>
<td align="center"><code>#1B1B1E</code></td>
<td align="center"><code>#F3EFE7</code></td>
<td align="center">Raised surfaces</td>
</tr>
<tr>
<td align="center"><code>border</code></td>
<td align="center"><code>#2B2B2F</code></td>
<td align="center"><code>#E6DFD2</code></td>
<td align="center">Borders, hairlines</td>
</tr>
<tr>
<td align="center"><code>border_soft</code></td>
<td align="center"><code>#222227</code></td>
<td align="center"><code>#ECE6DA</code></td>
<td align="center">Hairlines inside cards</td>
</tr>
<tr>
<td align="center"><code>text</code></td>
<td align="center"><code>#F5F2EC</code></td>
<td align="center"><code>#171512</code></td>
<td align="center">Primary text</td>
</tr>
<tr>
<td align="center"><code>muted</code></td>
<td align="center"><code>#A09C94</code></td>
<td align="center"><code>#6F6A61</code></td>
<td align="center">Secondary text</td>
</tr>
<tr>
<td align="center"><code>faint</code></td>
<td align="center"><code>#76726A</code></td>
<td align="center"><code>#A8A29A</code></td>
<td align="center">Tertiary text</td>
</tr>
<tr>
<td align="center"><code>sky</code></td>
<td align="center"><code>#7DD3FC</code></td>
<td align="center"><code>#0284C7</code></td>
<td align="center">Accent (info, links, logo bar)</td>
</tr>
<tr>
<td align="center"><code>green</code></td>
<td align="center"><code>#4ADE80</code></td>
<td align="center"><code>#16A34A</code></td>
<td align="center">Success, playing state</td>
</tr>
<tr>
<td align="center"><code>amber</code></td>
<td align="center"><code>#FBBF24</code></td>
<td align="center"><code>#D97706</code></td>
<td align="center">Warning, busy state</td>
</tr>
<tr>
<td align="center"><code>red</code></td>
<td align="center"><code>#F87171</code></td>
<td align="center"><code>#DC2626</code></td>
<td align="center">Error, stop recording dot</td>
</tr>
</tbody>
</table>

Traffic-light dots in framed screenshots use `red` / `amber` / `green`.
The theme-aware banner (1200×420, rounded corners) centers the logo mark and
the **OpenAudio** wordmark over a soft sky-to-mint gradient that swaps between
dark and light. The wave dividers layer five flowing sky-to-green ribbons
with a soft edge fade, and cards pair a plain serif caption with a real TUI
capture. Platform badges in `platforms/` are local dark/light pills for
Windows, Linux, macOS, and Android/Termux.

## Notes on screenshots

The TUI itself is a dark-only interface, so the terminal capture inside
every framed screenshot is the authentic dark UI in both variants. The
**light** variant places that capture in a light card frame (white card,
light border, dark header text); the **dark** variant uses a black card.
No light-mode TUI is faked. On a graphics-capable terminal the Stream cover
art renders as an image; headless captures composite the demo cover over
the art region to match that appearance.

## Inventory

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Path</th>
<th align="center">Contents</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>screenshots/&lt;tab&gt;.png/.webp</code></td>
<td align="center">Raw terminal capture</td>
</tr>
<tr>
<td align="center"><code>screenshots/&lt;tab&gt;-dark.png/.webp</code></td>
<td align="center">Framed dark card</td>
</tr>
<tr>
<td align="center"><code>screenshots/&lt;tab&gt;-light.png/.webp</code></td>
<td align="center">Framed light card</td>
</tr>
<tr>
<td align="center"><code>brand/logo-dark.svg</code>, <code>brand/logo-light.svg</code></td>
<td align="center">Logo masters, one per theme</td>
</tr>
<tr>
<td align="center"><code>brand/banner.svg</code></td>
<td align="center">Responsive banner master (dark/light gradient, centered logo and wordmark via media query)</td>
</tr>
<tr>
<td align="center"><code>brand/divider.svg</code> (+ <code>-dark</code>/<code>-light</code>)</td>
<td align="center">Layered wave section divider (static SVG master; mirrors <code>-dark</code>)</td>
</tr>
<tr>
<td align="center"><code>brand/divider-dark.webp</code>, <code>divider-light.webp</code></td>
<td align="center">Animated 24-frame layered wave dividers used in the README</td>
</tr>
<tr>
<td align="center"><code>brand/*-dark.*</code>, <code>brand/*-light.*</code></td>
<td align="center">Logo per theme, plus banner and mark rasters (SVG + PNG + WebP)</td>
</tr>
<tr>
<td align="center"><code>icons/&lt;name&gt;-dark.svg</code>, <code>&lt;name&gt;-light.svg</code></td>
<td align="center">24px stroke icons</td>
</tr>
<tr>
<td align="center"><code>platforms/&lt;os&gt;-dark.svg</code>, <code>&lt;os&gt;-light.svg</code></td>
<td align="center">Local platform pills for <code>windows</code>, <code>linux</code>, <code>macos</code>, and <code>android</code></td>
</tr>
<tr>
<td align="center"><code>cards/&lt;tab&gt;.webp</code></td>
<td align="center">Captioned screenshot cards used in the README</td>
</tr>
<tr>
<td align="center"><code>diagrams/architecture-dark.svg</code>, <code>architecture-light.svg</code></td>
<td align="center">Architecture diagram</td>
</tr>
<tr>
<td align="center"><code>demo/tour.gif</code>, <code>demo/tour.webp</code></td>
<td align="center">Animated story tour (search → playing → lyrics)</td>
</tr>
<tr>
<td align="center"><code>demo/full-tour.gif</code>, <code>demo/full-tour.webp</code> (+ poster)</td>
<td align="center">Full-screen animated tour of all five tabs</td>
</tr>
<tr>
<td align="center"><code>banner.webp</code>, <code>&lt;tab&gt;.png</code>, <code>tour.webp</code> (this folder)</td>
<td align="center">Legacy paths for the current README</td>
</tr>
</tbody>
</table>

Tabs captured: `download`, `search`, `stream`, `library`,
`library-playlists`, `library-artists`, `settings`.

The banner renders a separate dark and light gradient, centers the mark and
wordmark, and adapts through `banner.svg` for theme-aware Markdown clients;
`banner.webp` at the `docs/assets/` root mirrors the dark raster for legacy
README links. The platform pills use local SVG assets rather than remote
badge services.

## Regenerate

```powershell
.venv\Scripts\python.exe scripts\capture_assets.py
```

Requires Windows fonts (Cascadia Code, Segoe UI) for screenshot rendering
and Microsoft Edge (headless) for rasterising the brand SVGs. Captures are
seeded with real track metadata (The Weeknd's *After Hours*) and cached cover
art in a temporary library - no network access is needed.

---

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
