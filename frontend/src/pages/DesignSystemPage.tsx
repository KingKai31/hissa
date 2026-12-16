import { FadeUp } from '@/components/motion/FadeUp'
import { AlertDialog } from '@/components/ui/alert-dialog'
import { Button, buttonVariants } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { DropdownMenu } from '@/components/ui/dropdown-menu'
import { Tabs } from '@/components/ui/tabs'
import { cn } from '@/lib/cn'
import { useTheme } from '@/lib/theme'
import { ValueStates } from './ValueStates'
import { CoreComponents } from './CoreComponents'

// Full class names so Tailwind can see them.
const SWATCHES = [
  ['bg', 'bg-bg'],
  ['surface', 'bg-surface'],
  ['surface-muted', 'bg-surface-muted'],
  ['border', 'bg-border'],
  ['border-strong', 'bg-border-strong'],
  ['text-primary', 'bg-text-primary'],
  ['text-secondary', 'bg-text-secondary'],
  ['text-tertiary', 'bg-text-tertiary'],
  ['accent-subtle', 'bg-accent-subtle'],
  ['proposed-border', 'bg-proposed-border'],
  ['proposed-bg', 'bg-proposed-bg'],
  ['success', 'bg-success'],
  ['warning', 'bg-warning'],
  ['info', 'bg-info'],
  ['accent', 'bg-accent'],
  ['accent-hover', 'bg-accent-hover'],
  ['accent-contrast', 'bg-accent-contrast'],
  ['danger', 'bg-danger'],
  ['overlay', 'bg-overlay'],
]

const TYPE_SCALE = [
  ['text-2xl', '28px'],
  ['text-xl', '22px'],
  ['text-lg', '18px'],
  ['text-base', '16px'],
  ['text-sm', '14px'],
  ['text-xs', '12px'],
]

const LANGUAGES = [
  ['en', 'English', 'The family land record'],
  ['hi', 'हिन्दी', 'पारिवारिक भूमि का अभिलेख'],
  ['mr', 'मराठी', 'कुटुंबाच्या जमिनीची नोंद'],
  ['kn', 'ಕನ್ನಡ', 'ಕುಟುಂಬದ ಜಮೀನಿನ ದಾಖಲೆ'],
]

const popup =
  'fixed inset-x-4 top-1/4 mx-auto max-w-sm rounded-card border border-border bg-surface p-6'
const backdrop = 'fixed inset-0 bg-overlay/50'

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <FadeUp className="border-t border-border py-8">
      <h2 className="mb-4 text-xl font-semibold">{title}</h2>
      {children}
    </FadeUp>
  )
}

export function DesignSystemPage() {
  const { theme, toggle } = useTheme()

  return (
    <main className="mx-auto max-w-3xl px-4 py-6">
      <header className="flex flex-wrap items-center justify-between gap-4 pb-6">
        <h1 className="text-2xl font-semibold">Design system</h1>
        <Button onClick={toggle} aria-pressed={theme === 'dark'}>
          Dark mode: {theme === 'dark' ? 'on' : 'off'}
        </Button>
      </header>

      <CoreComponents />
      <ValueStates />

      <Section title="Colour tokens">
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {SWATCHES.map(([name, className]) => (
            <li key={name}>
              <div className={cn('h-16 rounded-control border border-border-strong', className)} />
              <code className="text-xs text-text-secondary">{name}</code>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Type scale">
        {TYPE_SCALE.map(([className, px]) => (
          <p key={className} className={className}>
            Hissa हिस्सा ಪಾಲು{' '}
            <span className="text-xs text-text-secondary">
              {className} · {px}
            </span>
          </p>
        ))}
      </Section>

      <Section title="Languages">
        <dl className="space-y-4">
          {LANGUAGES.map(([lang, name, sample]) => (
            <div key={lang} lang={lang}>
              <dt className="text-xs text-text-secondary">{name}</dt>
              <dd className="text-lg">
                {sample} · 1/4 <strong className="font-semibold">{sample.split(' ')[0]}</strong>
              </dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section title="Primitives">
        <div className="flex flex-wrap gap-3">
          <Dialog.Root>
            <Dialog.Trigger className={buttonVariants({ variant: 'primary' })}>
              Open dialog
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Backdrop className={backdrop} />
              <Dialog.Popup className={popup} render={<FadeUp />}>
                <Dialog.Title className="text-lg font-semibold">Dialog</Dialog.Title>
                <Dialog.Description className="my-4 text-text-secondary">
                  Enters with the fade-up transition. Press Esc to close.
                </Dialog.Description>
                <Dialog.Close className={buttonVariants()}>Close</Dialog.Close>
              </Dialog.Popup>
            </Dialog.Portal>
          </Dialog.Root>

          <AlertDialog.Root>
            <AlertDialog.Trigger className={buttonVariants()}>Open alert</AlertDialog.Trigger>
            <AlertDialog.Portal>
              <AlertDialog.Backdrop className={backdrop} />
              <AlertDialog.Popup className={popup} render={<FadeUp />}>
                <AlertDialog.Title className="text-lg font-semibold">Alert dialog</AlertDialog.Title>
                <AlertDialog.Description className="my-4 text-text-secondary">
                  Needs an explicit choice; clicking outside does not close it.
                </AlertDialog.Description>
                <AlertDialog.Close className={buttonVariants()}>Cancel</AlertDialog.Close>
              </AlertDialog.Popup>
            </AlertDialog.Portal>
          </AlertDialog.Root>

          <DropdownMenu.Root>
            <DropdownMenu.Trigger className={buttonVariants()}>Open menu</DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Positioner sideOffset={4}>
                <DropdownMenu.Popup className="rounded-control border border-border bg-surface p-1">
                  {['First item', 'Second item', 'Third item'].map((item) => (
                    <DropdownMenu.Item
                      key={item}
                      className="cursor-default rounded-badge px-4 py-2 data-[highlighted]:bg-surface-muted"
                    >
                      {item}
                    </DropdownMenu.Item>
                  ))}
                </DropdownMenu.Popup>
              </DropdownMenu.Positioner>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </div>

        <Tabs.Root defaultValue="one" className="mt-6">
          <Tabs.List className="flex border-b border-border">
            {['one', 'two', 'three'].map((value) => (
              <Tabs.Tab
                key={value}
                value={value}
                className="min-h-touch px-4 capitalize data-[active]:border-b-2 data-[active]:border-accent"
              >
                Tab {value}
              </Tabs.Tab>
            ))}
          </Tabs.List>
          {['one', 'two', 'three'].map((value) => (
            <Tabs.Panel key={value} value={value} className="py-4">
              Panel {value}
            </Tabs.Panel>
          ))}
        </Tabs.Root>
      </Section>
    </main>
  )
}
