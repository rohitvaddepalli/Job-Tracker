# UI/UX Design Specification: Job Tracker

## 1. Design Philosophy

Job searching is stressful; the interface should feel **calm, crisp, and immediately scannable**. Job Tracker uses a clean, productivity-first aesthetic inspired by Linear and Notion: neutral light surfaces, high-contrast typography, restrained semantic status accents, and zero visual clutter.

## 2. Visual Design System

### 2.1 Color Palette

| Token | Hex | Usage |
| :--- | :--- | :--- |
| `bg-canvas` | `#F8FAFC` | Main app background (Slate 50) |
| `bg-surface` | `#FFFFFF` | Job cards, modals, timeline drawer, top navigation |
| `border-subtle` | `#E2E8F0` | Card borders, table dividers, column outlines |
| `text-primary` | `#0F172A` | Company names, headings, primary metrics |
| `text-secondary` | `#475569` | Role titles, timestamps, AI summaries |
| `brand-primary` | `#2563EB` | Primary buttons, active tab indicators, focus rings |
| `status-applied` | `#3B82F6` / `#EFF6FF` | Applied badge & column accent (Blue) |
| `status-assessment` | `#8B5CF6` / `#F5F3FF` | Online assessment / coding test accent (Violet) |
| `status-interview` | `#D97706` / `#FFFBEB` | Interview stage accent (Amber) |
| `status-offer` | `#059669` / `#ECFDF5` | Offer received accent (Emerald) |
| `status-rejected` | `#DC2626` / `#FEF2F2` | Rejected status accent (Rose/Red) |

### 2.2 Typography
- **Font Family:** `Inter` (UI and body text), `JetBrains Mono` (timestamps, thread IDs, AI JSON debug inspector).
- **Scale:** Page title `20px / 600`, KPI figures `24px / 700`, Card company title `14px / 600`, Role subtitle `13px / 400`, Badges & metadata `11px / 500`.

## 3. Core Screens & Layouts

### 3.1 Persistent Top Navigation Bar
- **Left:** Job Tracker logo + live **Gmail Sync Status Pill** (green pulsing dot: `Gmail Connected · Synced 2m ago`, clickable to trigger manual sync).
- **Center:** Global search bar (`Search company, role, or recruiter...`).
- **Right:** View switcher (`Kanban` / `Table`), **+ Add Job** button, **Notification Bell** with unread counter badge, and user profile menu.

### 3.2 KPI Summary Strip (Top of Dashboard)
Four compact, equal-width metric cards directly above the board:
1. **Total Applied** (count + this week delta)
2. **Active Pipelines** (`Assessment` + `Interview` count)
3. **Response Rate** (`(Non-applied / Total) * 100%`)
4. **Action Required** (count of unread follow-ups with deadlines or interview invites, clickable to filter)

### 3.3 Kanban Board View (Default)
- Five horizontally scrollable columns on desktop (`Applied`, `Assessment`, `Interview`, `Offer`, `Rejected`), each with a colored top dot, stage title, and live count pill.
- **Job Card Anatomy:**
  - Company monogram avatar + Company Name (bold) + relative time (`2h ago`).
  - Role Title (1 line, truncated cleanly).
  - Latest AI Event Summary snippet (max 2 lines, muted text).
  - Footer row: email count badge (e.g., `3 emails`), source tag (`Greenhouse`, `Direct`), and a pulsing amber **"Action Needed"** pill if an unread follow-up requires a reply or has an upcoming deadline.
- Supports drag-and-drop between columns (`@dnd-kit`) and keyboard/button status switching for accessibility.

### 3.4 Table View
- Compact, sortable data table with columns: `Company & Role`, `Status`, `Latest Update (AI Summary)`, `Emails`, `Applied Date`, `Last Activity`, and quick-action menu (`View Timeline`, `Open in Gmail`).

### 3.5 Application Timeline Drawer (Slide-Over Panel)
Clicking any job card opens a `480px`-wide right-hand slide-over drawer without leaving the board:
- **Header:** Company, role, editable status dropdown, manual notes field, and **"Open in Gmail"** button.
- **Chronological Email Timeline:** Vertical timeline listing every linked `EmailEvent` newest-first:
  - Event type badge (`Interview Invite`, `Coding Assessment`, `Application Confirmed`, `Recruiter Reply`).
  - Sender name/email + exact date/time.
  - Email subject line + AI-generated 1-sentence summary.
  - Extracted deadline callout box if `deadline_iso` is present.

### 3.6 Notification Center & Live Toasts
- **Toast Popup:** Bottom-right slide-in toast when a new follow-up arrives (e.g., *"Interview Invite · Stripe — Technical screen scheduled for Thursday"*), with a direct **"View Job"** button.
- **Notification Dropdown:** Anchored to the top-right bell icon; lists unread and recent follow-up alerts with "Mark all read" and direct links to the relevant Application Timeline Drawer.

## 4. Responsive & Accessibility Guidelines

- **Desktop (`>= 1024px`):** Full 5-column Kanban board, 4-column KPI strip, side-by-side search and controls.
- **Tablet (`768px–1023px`):** 2-column KPI grid, horizontal scroll Kanban with snap points, full-height drawer.
- **Mobile (`< 768px`):** Compact status-pill filter bar switching between single-column lists or Table view, full-screen drawer modal, 44px minimum touch targets.
- **Accessibility:** WCAG AA `>= 4.5:1` text contrast across all status badges, keyboard-navigable cards and drawer (`Esc` closes drawer), and `aria-live="polite"` announcements for incoming email notifications.
