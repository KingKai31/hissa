# frontend - design system foundation (no product screens yet)

`npm install`, `npm run dev`, `npm test`, `npm run build`. The page served is a token/primitive test page.

- Tokens: `src/styles/tokens.css` (colours), `tailwind.config.ts` (spacing, radius, type)
- Fonts: chosen by `lang` (`hi`, `mr`, `kn`) or `.font-devanagari` / `.font-kannada`
- Primitives: `src/components/ui` (Base UI), `cn()` in `src/lib/cn.ts`, `FadeUp` in `src/components/motion`

## Spec components (`src/components/hissa`)

`ProposedValue` / `ConfirmedValue`, `CheckOutcome`, `StatusBadge`, `Load`. Strings come from `src/i18n` (en/kn/mr copied from hissa-prod; not verified by a native speaker). Preview with `?lang=en|kn|mr`.

Case Overview preview: `?view=overview&scenario=active|<state>|<BLOCKED_code>&parcel=1`.
Documents and Defects previews: `?view=documents` (`&delay=ms`), `?view=defects`.

`/` is the app (demo sign-in, one synthetic case); the token test page is `?view=design`.
