# Provenance

This file records the origin and licensing basis of OpenAudio and the
boundaries of what code it may include.

## Fork point

- **Upstream project:** OpenTunes (`radiantfalcon/OpenTunes`)
- **Upstream repository:** https://github.com/radiantfalcon/OpenTunes
- **Fork-point commit:** `29ffbdbae9a4ef34b74739f6c39eb8b2fdac1197`
- **Commit title:** "Bump version to 1.0.1 and update description"
- **Commit date:** 2026-09-28
- **License at fork point:** MIT (SPDX: `MIT`)
- **First OpenAudio commit:** `1bff2ed8d12085c7acc05f9c84bdc93011dea340`
  (2026-11-23)
- **License of OpenAudio:** MIT (see `LICENSE` and `NOTICE`)

OpenAudio's history branches directly from the fork-point commit. No upstream
OpenTunes commits made after the fork point are merged into this repository.

### Evidence at the fork point

At `29ffbdbae9a4ef34b74739f6c39eb8b2fdac1197`, the upstream project was
explicitly MIT-licensed:

- `LICENSE` contained the MIT License with the notice
  `Copyright (c) 2026 radiantfalcon`. That file had been added by commit
  `07c531683592dc484ab6624938a6c47517bbbf6a` ("Add MIT License", 2026-09-01)
  and was unchanged at the fork point.
- `pyproject.toml` contained:

  ```toml
  license = { text = "MIT" }
  authors = [{ name = "radiantfalcon" }]
  ```

  together with the classifier `"License :: OSI Approved :: MIT License"`.
- `README.md` identified the project as OpenTunes.

## Upstream license change after the fork

After the fork point, upstream OpenTunes added a GNU GPL v3.0 license file in
commit `5c4f0d8311424e477a92c47053081d9a30021e59` ("Add LICENSE file",
2026-12-12). As of 2026-12-23, GitHub classifies the upstream repository as
GPL-3.0.

That later change does not apply to the OpenTunes snapshot from which
OpenAudio was forked. OpenAudio obtained its upstream code under the MIT
License at commit `29ffbdbae9a4ef34b74739f6c39eb8b2fdac1197`, and does not
incorporate code from the later GPL-licensed upstream revisions.

## License obligations

OpenAudio is distributed under the MIT License. `LICENSE` retains both
copyright notices:

- `Copyright (c) 2026 OpenAudio`
- `Copyright (c) 2026 radiantfalcon` (original OpenTunes code)

The MIT License requires its copyright notice and permission notice to be
included with all copies or substantial portions of the software. Keep
`LICENSE` and `NOTICE` together with source and packaged distributions, and do
not remove the upstream `radiantfalcon` notice from copies of derived code.

`NOTICE` summarizes the upstream attribution. `LICENSE` contains the complete
MIT License text.

## Third-party material

- Runtime dependencies listed in `pyproject.toml` are installed separately and
  remain under their own licenses; their source code is not vendored here.
- The Inter and Space Grotesk font files under `docs/assets/brand/fonts`,
  including copies embedded in documentation SVGs, are third-party
  documentation assets distributed under the SIL Open Font License 1.1 by
  their respective authors. Their copyright notices and full license text are
  in `docs/assets/brand/fonts/OFL.txt`. They are not part of the
  OpenTunes-derived source code and are not covered by the copyright notices
  above.
