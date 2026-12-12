# Design system

RoleFit is a clean, professional job-seeker brand. The wordmark is **RoleFit** and the tagline is **Align. Optimize. Prepare.**

> **Brand asset note:** `frontend/public/brand/` does not yet contain final logo files. A temporary `BrandMark` text wordmark (`RoleFit`) is in place until final brand assets are provided.

## Design tokens

Defined in `frontend/src/styles/globals.css` using Tailwind CSS v4 `@theme` tokens:

| Token | CSS Variable | Hex | Use |
| --- | --- | --- | --- |
| Primary navy | `--color-navy` | `#0b2545` | Wordmark, headings, primary buttons, focus outlines |
| Navy hover | `--color-navy-hover` | `#13345e` | Primary button hover state |
| Brand teal | `--color-teal` | `#009b8e` | Brand accent, secondary CTAs, progress indicators |
| Teal hover | `--color-teal-hover` | `#008277` | Secondary button hover, teal text on light tint |
| Teal soft | `--color-teal-soft` | `#e6f6f4` | Subtle accent surfaces and active icon tint |
| Canvas | `--color-canvas` | `#f8fafc` | Default page background |
| Surface | `--color-surface` | `#ffffff` | Cards, navigation shell, dialogs |
| Surface subtle | `--color-surface-subtle` | `#f1f5f9` | Hover backgrounds, skeletons, secondary chips |
| Ink / Text | `--color-ink` | `#172033` | Default body text |
| Muted text | `--color-muted` | `#48566b` | Secondary descriptions, hints, captions |
| Line | `--color-line` | `#e0e6ed` | Default card and layout borders |
| Line strong | `--color-line-strong` | `#cbd5e1` | Input and dropzone borders |
| Success | `--color-success` | `#16805d` | Matched requirements, positive status |
| Warning | `--color-warning` | `#d97706` | Underrepresented items, pending integration notices |
| Danger | `--color-danger` | `#c23934` | Validation errors, destructive actions |

## Typography and motion

- **Font**: Geist Sans (`--font-geist-sans`), with `Inter, system-ui, -apple-system, sans-serif` fallbacks.
- **Icons**: `lucide-react` at consistent 16px–20px sizing.
- **Surfaces**: Plain surfaces, 1px subtle borders (`--color-line`), minimal shadows (`shadow-xs`/`shadow-sm`), modest corner radii (`rounded-lg`, `rounded-xl`).
- **Accessibility**: Visible 2px `#0B2545` `:focus-visible` outlines, status indicators always paired with icon and text (never color alone), `prefers-reduced-motion` support in `globals.css`.

## Reusable UI components

Located under `frontend/src/components/ui/`:

- `Button` (`button.tsx`): `primary`, `secondary`, `outline`, `ghost`, `danger` variants; `sm`, `md`, `lg` sizes; `loading` state with `aria-busy`.
- `Card` (`card.tsx`): `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`.
- `Input` (`input.tsx`) & `Textarea` (`textarea.tsx`): Accessible `<label>`, hint, `aria-invalid`, `aria-describedby`, `role="alert"` error messages, and optional right adornment / character count.
- `Select` (`select.tsx`): Radix UI Select with accessible label, trigger, viewport, and error state.
- `Dialog` (`dialog.tsx`): Radix UI Dialog with overlay, focus trap, and accessible close control.
- `DropdownMenu` (`dropdown-menu.tsx`): Radix UI DropdownMenu for contextual item actions.
- `Tooltip` (`tooltip.tsx`): Radix UI Tooltip with `TooltipProvider` mounted in `RootLayout`.
- `NavigationItem` (`navigation-item.tsx`): Sidebar navigation link with `aria-current="page"`, icon, and optional milestone badge.
- `FileUpload` (`file-upload.tsx`): Keyboard-accessible drag-and-drop and file picker supporting `.pdf` and `.docx` up to 5 MB with client-side validation and selected file preview.
- `EmptyState` (`empty-state.tsx`) & `ErrorState` (`error-state.tsx`): Consistent empty and `role="alert"` error/notice surfaces.
- `Skeleton` & `SkeletonCard` (`skeleton.tsx`): Loading placeholders.
- `StatusIndicator` (`status-indicator.tsx`) & `Badge` (`badge.tsx`): Semantic status indicators paired with icons and text.
- `ProgressBar` & `StepIndicator` (`progress-indicator.tsx`): Accessible `role="progressbar"` and multi-step workflow stepper.
- `SectionHeading` (`section-heading.tsx`) & `PageHeader` (`page-header.tsx`): Consistent page and section hierarchy.

## Application shell and analysis presentation

- `BrandMark` (`frontend/src/components/brand-mark.tsx`): Wordmark component.
- `AppShell` (`frontend/src/components/app-shell.tsx`): Responsive sidebar, top bar, and mobile drawer for Workspace, Preparation, and Account routes.
- `ModuleUnavailable` (`frontend/src/components/module-unavailable.tsx`): Honest placeholder for planned future-milestone routes.
- `AnalysisResultView` (`frontend/src/features/analysis/analysis-result-view.tsx`): Typed presentation components (`OverallScoreCard`, `AlignmentBreakdownGrid`, `RequirementCoverageList`, `EvidenceRecommendationsList`) for future RoleFit results, backed by isolated sample data (`sample-analysis.ts`) for previews only.
