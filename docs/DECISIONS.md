# Owner Decisions Record (2026-12-16)

Approved alongside [STORY-BOOKS-ARCHITECTURE.md](./STORY-BOOKS-ARCHITECTURE.md):

1. **Repository & History Archive:** Existing `sgstory-books` v1 main (`30377f93dcf764cb5c87c07852739fe3899112f4`) is preserved permanently on branch `archive/sgstory-books-legacy` and annotated tag `archive/legacy-2026-12-16`. New `story-books` v2 architecture lands directly on `main`.
2. **v1 Character Casting Scope:** First release (`v2.0.0`) enforces `pregen_only` in the casting UI while preserving the extensible `characters` / `rulesets` / `chargen` schema and contracts for future guided custom creation.
3. **Preset Room Auto-Binding & Archive Retention:** Completed sessions auto-bind personal editions before reset, with optional player signature/stamp and a 24-hour signing deadline (early seal when all participants close the book). Resetting a preset table creates a fresh `book_instances` generation while preserving prior bound editions on participants' personal shelves.
4. **Distribution & Copyright Boundary:** Downloads and public repository inclusion strictly obey each book pack's license. `books/lockwood-manor` (CC BY-SA 4.0 + 100% original WebP art) ships in this public repository with full `ATTRIBUTION.md`. Copyrighted / non-CC private packs (such as *The Lightless Beacon*) are never committed to public GitHub and load cleanly via gitignored `books.local/` / `STORYBOOKS_EXTRA_BOOK_DIRS`.
5. **Beacon Parity:** Private `lightless-beacon` pack preserves exact original lighthouse rules (no flare capability) for 100% `B445T2` replay parity.
