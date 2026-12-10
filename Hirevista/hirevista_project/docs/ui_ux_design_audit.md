# HireVista — UI/UX, CSS-Build Health, GSAP-Readiness & Anti-Slop Diagnostic Audit

**Project Root:** `D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project`  
**Audit File:** `hirevista_project/docs/ui_ux_design_audit.md`  
**Verification Standard:** Strictly evidence-first from current files on disk with exact `file:line` citations. Browser Lighthouse / Core Web Vitals: **not measured**.

---

## 1. Current CSS / Build / Render Health Diagnosis (Urgent Baseline)

### 1.1 Root Cause of the `/dashboard/` Broken-Styles & Floating-Modal Incident
Recent browser testing on `http://127.0.0.1:8000/dashboard/` showed missing background/text/border colors, zero padding/margins/gaps, zero grid layout, only `fixed`/`rounded-*`/`text-center`/`border`/`flex` working, and `#validationModal` visible by default.

- **Exact Root Cause Verified on Disk:**
  1. **Stale 16 KB `styles.css` in browser cache (primary cause):** The previous Git `HEAD` build of `theme/static/css/dist/styles.css` (`16,164` bytes) contained **only** `.fixed`, `.rounded-xl`, `.rounded-2xl`, `.text-center`, `.border`, and `.flex`, and **omitted** `.bg-slate-950`, `.bg-indigo-600`, `.p-6`, `.grid`, and `.hidden`. Because templates originally referenced `/static/css/dist/styles.css` without a cache-busting query string, browsers serving a cached copy rendered the new HTML against that stale file.
  2. **Pre-hotfix `hidden` + `flex` dual-class collision on modals:** `#validationModal`, `#jobSelectionModal`, `#historyModal`, and `#settingsModal` previously carried both `hidden` and `flex` simultaneously; when `.hidden` was missing from the cached stylesheet, `.flex` forced `#validationModal` visible over the page.
  3. **Legacy PostCSS plugins in dev mode:** `postcss-simple-vars` and `postcss-nested` previously ran after `@tailwindcss/postcss`, rewriting Tailwind v4 nested `@supports` blocks in non-production builds.

### 1.2 Current On-Disk Build & Static Health (Verified Clean)
- **`theme/static_src/package.json`:** `tailwindcss@^4.1.0`, `@tailwindcss/postcss@^4.1.0`, `postcss@^8.5.3`, `postcss-cli@^11.0.1`, `gsap@^3.15.1`, `esbuild@^0.28.2`, `rimraf@^6.0.1`, `cross-env@^7.0.3`. *(Note: `postcss-nested` and `postcss-simple-vars` remain in `devDependencies` but are no longer active in `postcss.config.js`.)*
- **`theme/static_src/postcss.config.js`:** Clean Tailwind v4-only config (`plugins: { "@tailwindcss/postcss": {} }`).
- **`theme/static_src/src/styles.css`:** `@import "tailwindcss";` (L1) + 8 verified `@source` globs (`../../../accounts/templates/**/*.html`, `../../../accounts/forms.py`, `../../../users/templates/**/*.html`, `../../../users/forms.py`, `../../../admins/templates/**/*.html`, `../../../admins/forms.py`, `../../templates/**/*.html`, `./js/**/*.js`) + `@theme` tokens (L13–28) + `@layer base` (L30–67) + `@layer components` (L69–161). Zero `@apply` rules or malformed blocks.
- **Compiled `theme/static/css/dist/styles.css` vs `staticfiles/css/dist/styles.css`:**
  - Both files exist and are **byte-for-byte identical (`72,555` bytes)**; balanced braces (`1002` open / `1002` close); zero uncompiled `@apply` or `$var`.
  - All required Tailwind v4 tokens and utilities are present and valid:
    - `--spacing:.25rem` (offset `5682`)
    - `--color-slate-950:oklch(12.9% .042 264.695)` (offset `5218`)
    - `--color-indigo-600:oklch(51.1% .262 276.966)` (offset `3745`)
    - `.bg-slate-950{background-color:var(--color-slate-950)}` (offset `33161`)
    - `.bg-slate-50{background-color:var(--color-slate-50)}` (offset `32025`)
    - `.p-6{padding:calc(var(--spacing)*6)}` (offset `39919`)
    - `.grid{display:grid}` (offset `15792`)
    - **Cascade order:** `.flex{display:flex}` appears at offset **`15773`**, **before** `.hidden{display:none}` at offset **`15811`** (so `.hidden` wins in the cascade).
- **Modal `hidden` vs `flex` Audit (all 6 target modals verified clean):**
  - `users/templates/users/dashboard_users.html:10` (`#jobSelectionModal`): `hidden` only (no initial `flex`); JS toggles both `hidden` & `flex`.
  - `users/templates/users/dashboard_users.html:48` (`#validationModal`): `hidden` only (no initial `flex`); JS toggles both `hidden` & `flex`.
  - `users/templates/base_users.html:278` (`#historyModal`): `hidden` only (no initial `flex`); `toggleHistory()` toggles both.
  - `users/templates/base_users.html:362` (`#settingsModal`): `hidden` only (no initial `flex`); `toggleSettings()` toggles both.
  - `admins/templates/admins/view_cv.html:60` (`#preview-modal`): `hidden` only; `openModal`/`closeModal` toggle `hidden` & `flex`.
  - `users/templates/users/users_uploadcv.html:10` & `admins/templates/admins/upload_cv.html:12` (`#loading-screen`): `hidden` only; submit handler toggles `hidden` & `flex`.
- **Cache-busting & `findstatic` Verification:**
  - All 3 active bases append `?v=20261209b` to `styles.css` and `app.js`.
  - `.\env\Scripts\python.exe -B manage.py findstatic css/dist/styles.css --verbosity 2` resolves cleanly to:
    `D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project\theme\static\css\dist\styles.css`
  - *Operational note:* `hirevista_project/urls.py:49-50` appends `static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)` when `DEBUG=True`, so after any future `npm run build`, run `manage.py collectstatic --noinput` (or remove that duplicate static route) so `staticfiles/` never drifts from `theme/static/`.

---

## 2. Complete Template Inventory, Layout Blocks & Asset Pipeline

### 2.1 Complete HTML Template Table (27 Files)

> `hirevista_project/settings.py:161` configures `'DIRS': [BASE_DIR / 'templates']`, but no global `hirevista_project/templates/` folder exists on disk.

| Template Path | Lines | Extends | Partials Included | Linked View(s) & URL(s) | Status |
| :--- | :---: | :--- | :--- | :--- | :--- |
| `accounts/templates/base_accounts.html` | 61 | — | None | Inherited by `accounts/*` | **Active** |
| `accounts/templates/accounts/login.html` | 216 | `base_accounts.html` | None | `accounts.views.login_view` (`/accounts/login/`, `/admin-panel/login/`) | **Active** |
| `accounts/templates/accounts/signup.html` | 176 | `base_accounts.html` | None | `accounts.views.signup_view` (`/accounts/signup/`) | **Active** |
| `accounts/templates/accounts/admins_form.html` | 128 | `base_accounts.html` | None | `accounts.views.admins_form` (`/accounts/admins_form/`) | **Active** |
| `users/templates/base_users.html` | 573 | — | None | Inherited by `users/*` | **Active** |
| `users/templates/users/dashboard_users.html` | 556 | `base_users.html` | None | `users.views.dashboard` (`/dashboard/`, `/users/`, `/users/dashboard/`) | **Active** |
| `users/templates/users/users_uploadcv.html` | 340 | `base_users.html` | None | `users.views.uploadcv` (`/users/uploadcv/`) | **Active** |
| `users/templates/users/hasil_analisis_users.html` | 427 | `base_users.html` | None | `users.views.hasil_analisis`, `hasil_analisis_detail` (`/users/hasil-analisis/`, `/users/hasil-analisis/<id>/`) | **Active** |
| `users/templates/users/hasil_analisis_gagal.html` | 50 | `base_users.html` | None | None currently wired | **Orphan** |
| `admins/templates/base_admins.html` | 428 | — | None | Inherited by `admins/*` | **Active** |
| `admins/templates/admins/dashboard_admins.html` | 134 | `base_admins.html` | None | `admins.views.dashboard` (`/admin-panel/`) | **Active** |
| `admins/templates/admins/list_dashboard_admins.html` | 270 | `base_admins.html` | None | `admins.views.list_dashboard_admins` (`/admin-panel/list/`) | **Active** |
| `admins/templates/admins/detail.html` | 423 | `base_admins.html` | None | `admins.views.view_detail` (`/admin-panel/dashboard/view/<cv_id>/`) | **Active** |
| `admins/templates/admins/jobs.html` | 201 | `base_admins.html` | None | `admins.views.job_list` (`/admin-panel/jobs/`) | **Active** |
| `admins/templates/admins/form_add_jobs.html` | 226 | `base_admins.html` | None | `admins.views.job_create` (`/admin-panel/jobs/create/`) | **Active** |
| `admins/templates/admins/form_edit_jobs.html` | 226 | `base_admins.html` | None | `admins.views.job_edit` (`/admin-panel/jobs/edit/<job_id>/`) | **Active** |
| `admins/templates/admins/job_detail.html` | 83 | `base_admins.html` | None | `admins.views.job_detail` (`/admin-panel/jobs/<job_id>/detail/`) | **Active** |
| `admins/templates/admins/upload_cv.html` | 160 | `base_admins.html` | None | `admins.views.cv_upload`, `admin_upload_cv` (`/admin-panel/cv/upload/`, `/admin-panel/cv/admin-upload/`) | **Active** |
| `admins/templates/admins/view_cv.html` | 148 | `base_admins.html` | `admins/partials/cv_row.html` | `admins.views.cv_list` (`/admin-panel/cv/list/`) | **Active** |
| `admins/templates/admins/partials/cv_row.html` | 78 | — | Included at `view_cv.html:32,35` | Rendered inside `admins.views.cv_list` | **Active Partial** |
| `admins/templates/admins/notifications.html` | 103 | `base_admins.html` | None | `admins.views.notification_list` (`/admin-panel/notifications/`) | **Active** |
| `admins/templates/admins/edit_profile.html` | 215 | `base_admins.html` | None | `admins.views.edit_profile` (`/admin-panel/edit-profile/`) | **Active** |
| `admins/templates/admins/admin_user_list.html` | 73 | `base_admins.html` | None | `admins.views.admin_user_list` (`/admin-panel/users/list/`) | **Active** |
| `admins/templates/admins/admins_users_detail.html` | 81 | `base_admins.html` | None | `admins.views.admin_user_detail` (`/admin-panel/users/<user_id>/`) | **Active** |
| `theme/templates/base.html` | 19 | — | None | None (`theme/` has no views/urls) | **Unused** |
| `theme/templates/theme/base.html` | 96 | — | None | None | **Unused** |
| `theme/templates/theme/dashboard.html` | 83 | `theme/base.html` | None | None | **Unused** |

### 2.2 Base Layout `{% block %}` Map & Structural Chrome

| Base Layout | Blocks | Structural Chrome |
| :--- | :--- | :--- |
| `accounts/templates/base_accounts.html` | `title` (L8), `extra_css` (L21), `content` (L56), `extra_js` (L59) | Fixed top-right Alpine flash toast stack (`L26–53`); full-height `<main>`. No navbar/footer. |
| `users/templates/base_users.html` | `title` (L8), `extra_css` (L21), `content` (L200), `extra_js` (L571) | Sticky dark `<nav>` + Alpine mobile drawer (`L28–164`), flash toasts (`L167–196`), full-bleed `<main>`, dark `<footer>` with AJAX feedback form (`L204–273`), `#historyModal` (`L277–358`), `#settingsModal` (`L361–439`), core JS (`L443–569`). |
| `admins/templates/base_admins.html` | `title` (L8), `extra_css` (L21), `header_title` (L158), `content` (L353), `extra_js` (L426) | Mobile backdrop (`L30–39`), fixed `w-64` dark `<aside>` sidebar with 7 nav links (`L42–146`), sticky white `<header>` with notification & profile dropdowns (`L150–263`), flash toasts (`L266–293`), Alpine feedback modal (`L296–349`), inner scrollable `<main id="admin-main" data-gsap-scroller>` (`L352–354`), compact `<footer>` (`L357–362`), feedback JS (`L366–424`). |

### 2.3 Loaded CSS, JS, Fonts, Icons & CDNs

| Asset / Library | Exact Source / URL | Loaded In (`file:line`) | Blocking vs Async |
| :--- | :--- | :--- | :--- |
| Compiled Tailwind v4 CSS | `{% static 'css/dist/styles.css' %}?v=20261209b` (`72,555` B) | `base_accounts.html:15`, `base_users.html:15`, `base_admins.html:15` | Render-blocking `<link>` (desired for FOUC-free CSS) |
| Bundled GSAP 3.15.1 + ScrollTrigger | `{% static 'js/dist/app.js' %}?v=20261209b` (`118,811` B) | `base_accounts.html:19`, `base_users.html:19`, `base_admins.html:19` | `defer` |
| Alpine.js 3.x | `https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js` | `base_accounts.html:18`, `base_users.html:18`, `base_admins.html:18` | `defer` (single load/page) |
| SweetAlert2 v11 | `https://cdn.jsdelivr.net/npm/sweetalert2@11` | `base_accounts.html:17`, `base_users.html:17`, `base_admins.html:17` | `defer` |
| Boxicons 2.1.4 | `https://unpkg.com/boxicons@2.1.4/css/boxicons.min.css` | `base_accounts.html:14`, `base_users.html:14`, `base_admins.html:14` | Render-blocking `<link>` |
| Google Fonts | `Inter` (400–700), `Plus Jakarta Sans` (600–800), `JetBrains Mono` (500–600 on `users`/`admins`) | `base_accounts.html:13`, `base_users.html:13`, `base_admins.html:13` | `<link>` (`display=swap`) |
| Plotly.js 2.33.0 | `https://cdn.plot.ly/plotly-2.33.0.min.js` | `users/hasil_analisis_users.html:352`, `admins/detail.html:370` | Sync `<script>` at bottom of `<body>` (`extra_js`) |
| Legacy Play CDN + FontAwesome *(unused)* | `cdn.tailwindcss.com`, `font-awesome/6.0.0`, `Poppins` | `theme/templates/theme/base.html:9,12,15` ONLY | Unused template |

### 2.4 Static Images (`theme/static/img/`) & Unused Configs

| File | Size | Dimensions | Aspect Ratio | Where Rendered |
| :--- | :---: | :---: | :---: | :--- |
| `bg1.jpg` | `231,952` B | `1768x3142` | `0.56` (9:16 portrait) | `accounts/login.html:11` (CSS `background-image`) |
| `bg2.jpg` | `336,383` B | `1768x3142` | `0.56` (9:16 portrait) | `accounts/signup.html:11` (CSS `background-image`) |
| `cv1.jpg` | `381,005` B | `1414x2000` | `0.71` (A4 portrait) | `users/dashboard_users.html:344` (`<img>` `loading="lazy"`) |
| `cv2.jpg` | `332,106` B | `1414x2000` | `0.71` (A4 portrait) | `users/dashboard_users.html:347` (`<img>` `loading="lazy"`) |
| `cv3.jpg` | `213,613` B | `1414x2000` | `0.71` (A4 portrait) | `users/dashboard_users.html:353` (`<img>` `loading="lazy"`) |
| `cv4.jpg` | `264,006` B | `1414x2000` | `0.71` (A4 portrait) | `users/dashboard_users.html:356` (`<img>` `loading="lazy"`) |
| `cv5.jpg` | `276,731` B | `1414x2000` | `0.71` (A4 portrait) | `users/dashboard_users.html:359` (`<img>` `loading="lazy"`) |
| `cv6.jpg` | `312,230` B | `1414x2000` | `0.71` (A4 portrait) | `users/dashboard_users.html:350` (`<img>` `loading="lazy"`) |
| `favicon.svg` | `546` B | Vector SVG | `1.00` | All 3 active bases (`L10`) |
| `logo.svg` | `743` B | Vector SVG | `4.58` | `admins/detail.html:260` (`.print-only` header) |

- **Unused / Orphan Configs & Dependencies:**
  - `hirevista_project/package.json` (`tailwindcss ^4.1.8`, `autoprefixer`, no scripts) — duplicates `theme/static_src/package.json`.
  - `theme/static_src/tailwind.config.js` — legacy Tailwind v3 JS config, never imported by Tailwind v4.
  - `crispy_forms` & `crispy_bootstrap5` in `settings.py:43-44` — `0` template usages.
  - `postcss-nested` & `postcss-simple-vars` in `theme/static_src/package.json:21-22` — unused after `postcss.config.js` cleanup.

---

## 3. Current Visual Design System & Palette Lock Inventory

### 3.1 Locked Brand Color Palette (Actual Code Values)

| Role | Tailwind Classes Currently Used | Hex / Value | Where Applied |
| :--- | :--- | :--- | :--- |
| **Dark Canvas / Chrome** | `bg-slate-950`, `bg-slate-900` | `#020617`, `#0f172a` | Auth canvas (`base_accounts.html:23`), Candidate navbar/hero/footer (`base_users.html`, `dashboard_users.html`), Admin sidebar (`base_admins.html:42`) |
| **Light Canvas** | `bg-slate-50` | `#f8fafc` | Candidate workspace & jobs (`base_users.html:24`), Admin `<main>` (`base_admins.html:352`) |
| **Surface / Card** | `bg-white`, `bg-slate-900/90` (dark cards) | `#ffffff`, `rgba(15,23,42,0.9)` | Light cards across `users/` & `admins/`; Auth cards in `accounts/` |
| **Borders** | `border-slate-200/90`, `border-slate-300`, `border-slate-800` (dark) | `#e2e8f0`, `#cbd5e1`, `#1e293b` | Cards, inputs, dividers |
| **Text Hierarchy (Light)** | `text-slate-900`, `text-slate-700`, `text-slate-600`, `text-slate-500` | `#0f172a`, `#334155`, `#475569`, `#64748b` | Headings, body, secondary labels, captions |
| **Text Hierarchy (Dark)** | `text-white`, `text-slate-200`, `text-slate-300`, `text-slate-400` | `#ffffff`, `#e2e8f0`, `#cbd5e1`, `#94a3b8` | Auth & dark hero/nav/sidebar |
| **Primary Brand Accent** | `bg-indigo-600`, hover `bg-indigo-700` / `bg-indigo-500`, soft `bg-indigo-50 text-indigo-700`, links `text-indigo-400` / `text-indigo-600` | `#4f46e5`, `#4338ca`, `#6366f1`, `#eef2ff`, `#3730a3`, `#818cf8` | Primary CTAs, active nav, focus rings, brand marks, `@theme --color-brand-*` |
| **Status: Success** | `bg-emerald-50 text-emerald-700 ring-emerald-600/20`, `bg-emerald-600` | `#ecfdf5` / `#047857` / `#059669` | Approved CVs, active jobs, success toasts |
| **Status: Warning** | `bg-amber-50 text-amber-800 ring-amber-600/20`, `bg-amber-500` | `#fffbeb` / `#92400e` / `#f59e0b` | Pending review, countdowns, stars (`#f59e0b`) |
| **Status: Danger** | `bg-rose-50 text-rose-700 ring-rose-600/20`, `bg-rose-600` | `#fff1f2` / `#be123c` / `#e11d48` | Rejected/failed CVs, expired jobs, delete buttons |
| **Status: Info** | `bg-sky-50 text-sky-700`, `bg-violet-50 text-violet-700` | `#f0f9ff` / `#0369a1`, `#f5f3ff` / `#6d28d9` | Processing CVs, match-threshold badges |

### 3.2 Typography, Radii, Elevation & Visual Treatments
- **Fonts (`styles.css:14-16`):** Display `Plus Jakarta Sans` (`h1`–`h4` almost uniformly `font-extrabold tracking-tight`), Body `Inter` (`text-sm` / `text-xs`), Mono `JetBrains Mono` (KPI counters, step numbers `01..03`, match `%`, job countdowns).
- **Uppercase Micro-Labels:** `text-xs font-bold uppercase tracking-wider` used heavily on section kickers, table headers, and card sub-labels.
- **Radii & Shadows:** Cards `rounded-2xl shadow-sm` (`shadow-2xl` on modals & dark auth cards); inputs/buttons `rounded-xl`; badges/pills `rounded-full`.
- **Blur / Gradients / Orbs:** `backdrop-blur-sm/md` on sticky headers, all modal overlays, and 3 glass cards in Hero (`dashboard_users.html:115-135`); `blur-3xl` indigo/violet ambient orbs on Auth & Hero; linear gradients on brand squares (`from-indigo-500 to-indigo-600`) and Hero headline clip-text (`dashboard_users.html:81`).
- **Spacing Cadence:** Landing sections `py-20` (Hero `py-20 sm:py-28 lg:py-32`), cards `p-6`–`p-8`, grids `gap-5`–`gap-6`.

### 3.3 Current `forms.py` Widget & Component Inconsistencies
1. `accounts/forms.py:13-53` (`UserRegistrationForm`): Hardcodes `bg-gray-700 border-gray-600 rounded-lg` on all 6 signup inputs — visibly mismatches `login.html:123,138` and `admins_form.html:72,88` (`bg-slate-950/80 border-slate-700 rounded-xl`).
2. `users/forms.py:17` (`users_CVUploadForm.job_requirement`): Uses `block w-full mt-1 rounded-md border-gray-300 shadow-sm` with **no `px-*`/`py-*` padding** (relies on browser default `<select>` height) inside a `rounded-2xl` card.
3. `admins/forms.py:20-26,56,132` (`JobPostingForm`, `CVUploadForm`): Injects Bootstrap `class="form-control"` (styled via fallback `.form-control` in `styles.css:145-160`), while `form_add_jobs.html` and `form_edit_jobs.html` hand-code raw `<input>` HTML instead of rendering Django form fields.
4. `admins/forms.py:211` (`AdminCVUploadForm`): Includes `dark:*` classes inside a light-only admin panel.
5. `admins/forms.py:158,172,188` (`UserProfileForm`, `CompanyCoreInfoForm`, `CompanyContactInfoForm`): Inject `border-gray-300 rounded-lg` while manual inputs in `edit_profile.html:39,45,51` use `border-slate-300 rounded-xl`.

---

## 4. Page-by-Page Composition, UX, States & Accessibility Audit

### 4.1 Area Composition & Primary User Decision
- **A. Auth (`accounts/`):**
  - `login.html` / `signup.html`: 50/50 split (`bg1.jpg`/`bg2.jpg` dark overlay + value prop on left; dark form card on right). Primary decision: sign in or create candidate account (with secondary HR link). Missing: Google/LinkedIn OAuth buttons (despite `allauth` providers in `settings.py:48-49`) and Forgot Password flow.
  - `admins_form.html`: Centered single column (`max-w-2xl`) — header -> dismissible info box -> 6-field form.
- **B. Candidate Portal (`users/`):**
  - `dashboard_users.html` (serves both Public Landing and logged-in Candidate Home): Sticky dark nav -> Dark Hero + 3-step boxes -> White 3-card Features -> `slate-50` Recommended Jobs grid (no search/filter despite `data-job-type`/`data-experience` attrs) -> Dark `slate-900` CV Carousel -> Dark Feedback Footer. Primary decision: pick a job and upload CV.
  - `users_uploadcv.html`: Centered `max-w-3xl` single card — drag/drop zone -> file info & PDF preview -> position selector -> Analyze CTA -> Tips box.
  - `hasil_analisis_users.html`: Header + actions -> 2:1 grid (Plotly Top-5 horizontal bar chart + Summary card) -> 3-tab panel (`Kekuatan Utama`, `Saran Perbaikan`, `Informasi Perusahaan`).
  - Missing in `base_users.html`: Candidate notification bell (backend creates `Notification` rows + `/users/mark-notification-as-read/` exists); editable profile fields (`#settingsModal` fields are all `readonly`).
- **C. Admin / Recruiter Panel (`admins/`):**
  - `dashboard_admins.html`: Header + Add Job/Refresh -> 4 KPI cards -> clickable Job Category tiles. Sparse canvas: lacks recent applicants preview, pending queue shortcut, or trend chart.
  - `list_dashboard_admins.html`: Header -> Filter tabs (`Semua`/`Cocok`/`Kurang Cocok`) + conditional `Hapus Semua` -> vertical applicant cards with progress bar, Top-5 pills, and POST action buttons -> pagination. Missing: active Bulk Approve/Reject buttons (backend routes exist) and search input.
  - `detail.html`: Header + View CV/Print/Back -> 2:1 grid (Plotly chart + Summary + Download CV) -> 3-tab panel + `.print-only` A4 view.
  - `jobs.html` / `form_add_jobs.html` / `form_edit_jobs.html` / `job_detail.html`: Search + job rows with 1s countdowns + toggle/edit/delete; 14-field ungrouped create/edit forms.
  - `upload_cv.html` / `view_cv.html` / `partials/cv_row.html`: Single-file admin CV upload -> table of `other_uploads` & `resumes` with preview modal. Missing: live polling of `/admin-panel/cv/status/<id>/` and a parsed NER entity drawer.
  - `notifications.html`, `edit_profile.html` (2 Alpine tabs), `admin_user_list.html`, `admins_users_detail.html`.

### 4.2 UI States Audit (Empty / Loading / Error)

| View / Component | Empty State | Loading State | Error State | Gap Notes |
| :--- | :--- | :--- | :--- | :--- |
| `dashboard_users.html` (`#jobsGrid`) | Present (`L306-313`), generic message | Server-rendered | Flash toast only | No search/filter empty state |
| `dashboard_users.html` (`#jobSelectionModal`) | Present (`L457-464`) | Spinner + text (`L25-28`) | Generic error text (`L489-494`) | No "Retry" button on fetch failure |
| `base_users.html` (`#historyModal`) | Present (`L348-355`) with CTA copy | Server-rendered | None | No button inside empty state to go directly to Upload CV |
| `users_uploadcv.html` | Initial dropzone | 4-step overlay (`#loading-screen`) | SweetAlert2 modal (`L306,314`) | Loading steps use fixed 3.2s timer rather than real server progress |
| `hasil_analisis_users.html` | Empty `comments`/`suggestions` fallback text | Server-rendered | Orphan `hasil_analisis_gagal.html` | Chart shows `0%` bars cleanly on spaCy fallback, but doesn't explain why scores are `0%` |
| `dashboard_admins.html` | Present (`L120-131`) with CTA to `jobs_list` | Server-rendered | Flash toast | No loading feedback on `?refresh=1` |
| `list_dashboard_admins.html` | Present (`L226-233`) | Server-rendered | Flash toast | No "Reset filter" link inside empty state |
| `jobs.html` | Present (`L145-156`) with CTA | Server-rendered | Flash toast | Doesn't distinguish "0 jobs total" vs "0 search matches" |
| `view_cv.html` | Present (`L44-55`) with CTA | Per-row spinner (`cv_row.html:47`) | Red `Gagal` pill (`cv_row.html:42`) | No auto-poll for `Memproses` rows; no error detail tooltip on `Gagal` |
| `notifications.html` | Present (`L56-63`) | Server-rendered | Silent `.then()` (no `.catch()`!) | `markAsRead`/`markAllRead` (`L74-100`) lack `.catch()` error handling |
| `admin_user_list.html` | Present (`L62-69`) | Server-rendered | Flash toast | Clean empty state |

### 4.3 Accessibility & Semantics Audit (`file:line` Evidence)
1. **Duplicate `<h1>` on Every Admin Page:** `admins/templates/base_admins.html:157` renders `<h1 ...>{% block header_title %}{% endblock %}</h1>` in `<header>`, while EVERY Admin child template ALSO renders its own `<h1>` in `{% block content %}` (`dashboard_admins.html:13`, `list_dashboard_admins.html:13`, `jobs.html:13`, `detail.html:42` + print `L257` = **3 `<h1>` tags on `detail.html`**!). Change topbar header title to `<p>` or `<span>`.
2. **All `265` Decorative Icons Missing `aria-hidden="true"` & Tailwind v4 Button Cursor Gap:**
   - Automated scan confirmed `265` `<i>` Boxicon tags across templates and **`0` have `aria-hidden="true"`**.
   - **Icon-only `<button>` elements missing `aria-label`:** **`0`** (every icon-only button currently sets `aria-label` or `:aria-label`).
   - **Missing `cursor-pointer` on `<button>` (`11` occurrences — important in Tailwind v4 where default `<button>` cursor changed to `default`):** `accounts/admins_form.html:46`, `accounts/login.html:58,141`, `accounts/base_accounts.html:47`, `admins/base_admins.html:56,153,288`, `users/base_users.html:113,139,143,190`. *(Disabled submit buttons in `base_users.html:264`, `base_admins.html:340`, `users_uploadcv.html:132`, and `admins/upload_cv.html:80` properly set `disabled:cursor-not-allowed`.)*
3. **Images Missing Explicit `width`/`height` (CLS Risk) & Hero CSS Background:**
   - All 7 `<img>` elements (`admins/detail.html:260`, `users/dashboard_users.html:344,347,350,353,356,359`) have `alt` text, but **none** declare `width`/`height` attributes or `aspect-[1414/2000]`.
   - `login.html:11` and `signup.html:11` load `bg1.jpg`/`bg2.jpg` as inline CSS `background-image` (no `fetchpriority="high"` or responsive `srcset`).
4. **Clickable Non-Button Element & Unassociated Labels:**
   - `users/users_uploadcv.html:58`: `<div id="drop-area" role="button" tabindex="0">` wraps a child `<button id="browse-btn">` (interactive element nested inside `role="button"` — WCAG violation; prefer `<label>` or separate sibling trigger).
   - `users/base_users.html:376,381,386,391`: `<label>` tags on `#settingsModal` readonly inputs lack `for`/`id` pairs.
   - `admins/list_dashboard_admins.html:243-263` & `users/dashboard_users.html:381` (carousel dots `h-2.5 w-2.5` = `10x10px`) & `admins/partials/cv_row.html:54-68` (`p-2` ≈ `36x36px`): tap targets fall below WCAG `44x44px` minimum on touch screens.
5. **Focus Outline Handling:** `styles.css:47-50` defines global `:focus-visible`, which is good, **but** `39` inputs/buttons across 9 templates (`form_add_jobs.html` x12, `form_edit_jobs.html` x12, `base_users.html` x4, `admins_form.html` x3, `edit_profile.html` x3, `login.html` x2, `signup.html` x1, `jobs.html` x1, `base_admins.html` x1) apply `focus:outline-none` paired with `focus:ring-2` (acceptable on inputs, but `focus-visible:ring-2` is cleaner on buttons).
6. **Modal Keyboard Focus Trapping:** All modals now support Escape-key dismissal and `role="dialog" aria-modal="true"`, **except** none trap `Tab` focus inside the modal or restore focus to the triggering button upon close.
7. **Document Basics:** Active bases all set `<html lang="id">`, unique `<title>`, `<meta name="viewport" content="width=device-width, initial-scale=1.0">` (zoom enabled), and semantic `<nav>`/`<header>`/`<main>`/`<footer>` landmarks. *(Unused `theme/templates/base.html` and `theme/base.html` still have `lang="en"`.)*
8. **Contrast Weak Spots:**
   - `admins/base_admins.html:62,79`: `text-slate-500` (`#64748b`) sidebar section labels on `bg-slate-950` (`#020617`) sit near the edge of AA small-text contrast (`~4.2:1` at `11px`).
   - `admins/base_admins.html:196` & `360`: `text-slate-400` (`#94a3b8`) on `bg-white` fails AA (`~2.5:1`).
   - `users/base_users.html:219`: `text-slate-500` copyright text on `bg-slate-950`.

---

## 5. Anti-Slop Diagnostic Scan (Exact `file:line` Evidence)

### 5.1 Copy & Honesty Tells
- **Literal Unicode Em Dashes (`—`, U+2014) — 23 Occurrences:**
  - All 21 active template `<title>` blocks (`accounts/login.html:5`, `signup.html:5`, `admins_form.html:5`, `users/dashboard_users.html:5`, `users_uploadcv.html:4`, `hasil_analisis_users.html:5`, `hasil_analisis_gagal.html:5`, `admins/base_admins.html:8`, `dashboard_admins.html:5`, `list_dashboard_admins.html:5`, `detail.html:5`, `jobs.html:5`, `form_add_jobs.html:4`, `form_edit_jobs.html:4`, `job_detail.html:5`, `upload_cv.html:5`, `view_cv.html:4`, `notifications.html:4`, `edit_profile.html:5`, `admin_user_list.html:4`, `admins_users_detail.html:4`).
  - Modal headings: `admins/detail.html:327` (`Pratinjau CV — ...`) and `users/hasil_analisis_users.html:303` (`Pratinjau CV — ...`).
- **AI Buzzwords / Generic Taglines (9 Occurrences):**
  - `accounts/login.html:31` (`AI-Powered CV Analysis & Talent Matching`), `L34` (`Temukan karier dan talenta terbaik dengan analisis AI.`).
  - `users/dashboard_users.html:77` (`Platform Analisis CV & Rekomendasi Karier Berbasis AI`).
  - `users/users_uploadcv.html:41` (`Analisis AI Otomatis`).
  - `admins/base_admins.html:360` (`AI-Assisted Recruitment Workspace`).
  - `accounts/admins_form.html:25`, `users/base_users.html:216`, `users/hasil_analisis_users.html:14`, `admins/detail.html:80`.
- **Decorative Emoji:** **0** in active templates! *(Only in unused `theme/templates/base.html:15` and `theme/templates/theme/base.html:66`: `❤️`.)*
- **Fake Stats / Placeholder Data:** **0** in active templates! *(Only in unused `theme/templates/theme/dashboard.html:29,41,53`: `125 Total Courses`, `850 Active Students`, `15 Upcoming Events`.)*
- **Wired Backend Endpoints Missing UI Controls:**
  - Candidate Notifications (`/users/mark-notification-as-read/`, `/users/mark-all-notifications-as-read/`) — no bell/inbox in `base_users.html`.
  - Admin Bulk Approve & Bulk Reject (`/admin-panel/bulk/approve/`, `/admin-panel/bulk/reject/`) — absent from `list_dashboard_admins.html`.
  - Admin CV Async Status Polling (`/admin-panel/cv/status/<id>/`) — not wired in `view_cv.html`.
  - `django-allauth` Google & LinkedIn OAuth (`settings.py:48-49`) — no OAuth buttons in `login.html` / `signup.html`.
  - Dead/placeholder notification links in `admins/base_admins.html:191`: every dropdown notification links to `admins:notification_list` rather than marking read or opening the related CV.

### 5.2 Visual & Decorative Slop Tells
- **Generic `bx-sparkles` AI Icon (11 Occurrences):**
  - Used as the **brand logo icon** in 7 places (`accounts/login.html:20,73`, `signup.html:18,49`, `admins_form.html:17`, `admins/base_admins.html:49`, `users/base_users.html:33,211`) plus eyebrow pills and CTA buttons (`users/dashboard_users.html:76`, `users/users_uploadcv.html:41,136`). Replace brand mark with the actual geometric `favicon.svg`/`logo.svg` SVG mark!
- **Blurred Indigo/Violet Ambient Glow Orbs (8 Occurrences):**
  - `accounts/login.html:13-14`, `accounts/signup.html:13`, `accounts/admins_form.html:9-10`, `users/dashboard_users.html:70-72` (`radial-gradient` + `w-96 h-96 rounded-full bg-indigo-*/20 blur-3xl` + `bg-violet-*/15 blur-3xl`).
- **Indigo-Violet Gradient Clip Text & Brand Squares:**
  - `users/dashboard_users.html:81` (`text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 via-violet-300 to-sky-300`), plus 6 identical `bg-gradient-to-br from-indigo-500 to-indigo-600` icon boxes.
- **Eyebrow Pill Badges Parked Above `<h1>` Repeating the Headline (4 Occurrences):**
  - `accounts/login.html:29-32`, `accounts/signup.html:26-29`, `users/dashboard_users.html:75-78`, `users/users_uploadcv.html:40-42`.
- **Excessive `backdrop-blur` Glassmorphism (18 Occurrences):**
  - Including 3 glass step cards (`users/dashboard_users.html:115,122,129`), eyebrow pill (`login.html:29`), both sticky headers, and every modal backdrop.
- **Arrow Icons/Entities on Buttons & Links (8 Occurrences):**
  - `accounts/login.html:78`, `signup.html:54`, `admins_form.html:122`, `admins/dashboard_admins.html:96,110`, `users/dashboard_users.html:98,295,301`.

### 5.3 Layout & App-Screen Tells
- **Monotonous Landing Rhythm & Zebra Striping (`users/dashboard_users.html`):**
  - Dark Nav (`slate-950`) → Dark Centered Text-Only Hero + 3 identical step boxes (`01/02/03`) → White centered heading + 3 identical feature cards (`Smart Matching`, `Insightful Feedback`, `Quick Application`) → Light `slate-50` 3-col job cards → Dark `slate-900` carousel → Dark `slate-950` footer. Zero real visual product preview in the hero.
- **Generic 4-KPI-Card Admin Dashboard (`admins/dashboard_admins.html`):**
  - 4 identical metric boxes floating above 4 category tiles with no immediate recruiter triage list (e.g., "Pelamar Menunggu Review").
- **Native Browser `confirm()` Calls (6 Occurrences despite SweetAlert2 loaded):**
  - `admins/jobs.html:134`, `admins/list_dashboard_admins.html:78,171,180,192`, `admins/partials/cv_row.html:66`.

---

## 6. Current GSAP Motion Layer & Conflict Map

### 6.1 JS Modules & Animation Inventory
- **Only 1 source module:** `theme/static_src/src/js/main.js` (`6,610` B) -> bundled via `esbuild` into `theme/static/js/dist/app.js` (`118,811` B).
- **Active `data-gsap*` Attributes Across Templates:**
  - `data-gsap="hero"` + `data-gsap-item`: Used on **all 20 active page templates** (`login.html`, `signup.html`, `admins_form.html`, `dashboard_users.html`, `users_uploadcv.html`, `hasil_analisis_users.html`, `hasil_analisis_gagal.html`, and all 13 active `admins/` pages).
  - `data-gsap="fade-up"`: `dashboard_users.html:143,181,322,340`, `hasil_analisis_users.html:115`, `dashboard_admins.html:89,120`, `list_dashboard_admins.html:26`, `detail.html:122`, `job_detail.html:29`, `view_cv.html:21,44`, `notifications.html:22`, `admin_user_list.html:20`.
  - `data-gsap="stagger"`: `dashboard_users.html:150,197`, `hasil_analisis_users.html:40`, `dashboard_admins.html:29,101`, `list_dashboard_admins.html:96`, `detail.html:67`, `jobs.html:39`, `notifications.html:24`, `admins_users_detail.html:28`.
  - `data-gsap="counter"`: `dashboard_admins.html:34,48,62,76` (4 KPI numbers).
  - `data-gsap="progress"`: `hasil_analisis_users.html:95`, `list_dashboard_admins.html:143`.
  - `data-gsap-hover="lift"`: `dashboard_users.html:151,159,167,199`, `dashboard_admins.html:30,44,58,72,103`.
  - `data-gsap="float"`: `login.html:13-14`, `signup.html:13`, `admins_form.html:9-10`, `dashboard_users.html:71-72`.
- **CSS & Alpine Motion:**
  - `styles.css:129-142` (`@keyframes hvFadeInDown` / `hvFadeOutUp`), `styles.css:80-94` (`.star-rating`), `animate-spin` (`users_uploadcv.html:12,18`, `upload_cv.html:14`, `cv_row.html:47`, `base_users.html:327`), `animate-pulse` (`jobs.html:93`).
  - Alpine `x-transition`: flash toasts (`base_accounts.html:34-39`, `base_users.html:177-182`, `base_admins.html:275-280`), dropdowns & drawers (`base_users.html:71-76,123-128`, `base_admins.html:33-38,174-179,239-244`), modals (`base_admins.html:300-305`, `detail.html:317-322`, `hasil_analisis_users.html:293-298`), dismissible banner (`admins_form.html:33-35`).

### 6.2 Motion Issues & Technical Conflict Flags
1. **Endless Loops (`repeat: -1`) Without Purpose or Pause Control:** `main.js:154-164` animates all **7 `data-gsap="float"` glow orbs** indefinitely (`duration: 5.5s+`, `repeat: -1, yoyo: true`) — runs > 5s with zero pause control and zero functional value. **Remove in redesign.**
2. **Stacked Generic Template Motion Everywhere:** Nearly every page header, grid, card, and list item fires `hero` + `fade-up` + `stagger` + `lift` simultaneously, making B2B admin screens feel bouncy instead of crisp. Reserve scroll reveals for public landing and keep recruiter admin views restrained (`<= 0.3s` subtle opacity/y entrances or none on dense tables).
3. **`prefers-reduced-motion` Coverage:** Good baseline (`main.js:27-40` uses `gsap.matchMedia()` and sets counters/progress bars immediately; `styles.css:164-173` neutralizes CSS animations/transitions). Gap: `main.js` does not re-check on dynamic content insertion (e.g., if job cards are re-rendered via JS).
4. **Technical Conflicts to Watch:**
   - **`transition-all`:** Currently `0` occurrences in active templates — keep it at `0` on any GSAP-animated node.
   - **`position: fixed` inside transformed ancestors:** Currently safe because all modals live outside `data-gsap` wrappers and `clearProps: "transform,opacity"` cleans up after entrance; never nest fixed modals inside `data-gsap` blocks.
   - **Plotly `#analysis-chart` sizing (`hasil_analisis_users.html:47`, `detail.html:73`):** Never animate chart containers with `scale` or `display: none` before `Plotly.newPlot()`, or call `Plotly.Plots.resize()` after animation.
   - **`overflow-hidden` clipping:** `jobs.html:37`, `list_dashboard_admins.html:95`, `view_cv.html:21` use `overflow-hidden`; never add `data-gsap-hover="lift"` to rows inside them.
   - **Admin `#admin-main` inner scroller (`base_admins.html:352`):** `main.js:10-18` detects `[data-gsap-scroller]` at load only; when Alpine tabs (`edit_profile.html`, `detail.html`) change scroll height dynamically, `window.HireVistaGSAP.refresh()` is not currently called.

---

## 7. "DO NOT BREAK" Functional & DOM/JS Contract Inventory

### 7.1 DOM IDs, Classes & `data-*` Attributes Queried by JS

| File:Line | Selector / Attribute | JS Consumer |
| :--- | :--- | :--- |
| `accounts/login.html:58` | `#show-admin-popup-btn` | `login.html:180` SweetAlert2 -> `accounts:admins_form` |
| `users/base_users.html:52,110,122,135,170,228,231,264,277,361,398` | `#openHistory`, `#menu-toggle`, `#dropdown-menu`, `#openHistoryMobile`, `#popup-alert`, `#feedbackForm`, `#id_feedback_text`, `#submitFeedbackBtn`, `#historyModal`, `#settingsModal`, `#passwordChangeForm` | `base_users.html:443-569` |
| `users/dashboard_users.html:9,24,37,47,54,197,329,333,341,363` | `#jobSelectionModal`, `#jobList`, `#uploadWithoutJob`, `#validationModal`, `#validationMessage`, `#jobsGrid`, `#cvPrev`, `#cvNext`, `#cvCarousel`, `#cvDots`, `.job-modal-option[data-job-id]` | `dashboard_users.html:370-555` |
| `users/users_uploadcv.html:10,20-31,53,58,60,66,73,79,80,82,89,91,132` | `#loading-screen`, `#step-1..4`, `#cv-upload-form`, `#drop-area`, `#fileElem`, `#browse-btn`, `#file-info`, `#file-name`, `#file-size`, `#remove-file`, `#pdf-preview`, `#pdf-frame`, `#analyze-btn`, `#job-requirement-select` (`users/forms.py:18`) | `users_uploadcv.html:169-339` |
| `users/hasil_analisis_users.html:47` | `#analysis-chart` | `hasil_analisis_users.html:372,424` Plotly |
| `admins/base_admins.html:189,314,317,340,352` | `#mark-all-read-form`, `#adminFeedbackForm`, `#id_admin_feedback_text`, `#submitAdminFeedbackBtn`, `#admin-main[data-gsap-scroller]` | `base_admins.html:185,366-424`, `main.js:11` |
| `admins/list_dashboard_admins.html:88` | `#bulk-action-form` (`input[name="filter"]`, `input[name="type"]`) | `list_dashboard_admins.html:78` |
| `admins/detail.html:73,365` | `#analysis-chart`, `#legend-data` (`json_script`) | `detail.html:373-421` Plotly |
| `admins/jobs.html:90` | `.countdown-timer[data-expires][data-job-id]` | `jobs.html:168-198` |
| `admins/form_add_jobs.html`, `form_edit_jobs.html` | `#gaji_nominal`, `#active_duration`, `#match_threshold`, `[required]` | `validateForm()` (`L168-224`) |
| `admins/upload_cv.html:11,32,36,46,50,57,58,69,71,80` | `#loading-screen`, `#cv-upload-form`, `#dropZone`, `#cv_file`, `#file-info`, `#file-name`, `#file-size`, `#pdf-preview`, `#pdf-frame`, `#upload-btn` | `upload_cv.html:91-159` |
| `admins/view_cv.html:30,57,60,61,66` + `partials/cv_row.html:54` | `#cv-table-body`, `#preview-modal`, `#modal-title`, `#modal-close-btn`, `#modal-content`, `.preview-btn[data-url][data-filename]` | `view_cv.html:75-146` |
| `admins/edit_profile.html:15,33,37,43,63` | `#edit-profile-tabs`, `#profile-tab-content`, `#full_name`, `#email`, `#company-tab-content`, `company_core_form.company_name.id_for_label`, `company_contact_form.website_url.id_for_label` | `edit_profile.html:144-214` |

### 7.2 Alpine.js v3 State & Custom Events
- `accounts/base_accounts.html:30` (`show`), `login.html:115` (`showPwd`), `admins_form.html:31` (`show`).
- `users/base_users.html:25,58,173` (`mobileMenuOpen`, `open`, `show`), `hasil_analisis_users.html:8,115` (`showCVModal`, `activeTab`).
- `admins/base_admins.html:24-26,164,217,271`: `mobileSidebarOpen`, `showFeedbackModal`, **`@close-feedback-modal.window="showFeedbackModal = false"`** (dispatched at `base_admins.html:409`), dropdown `open`, toast `show`.
- `admins/list_dashboard_admins.html:28,76`: `selectedStatus` + `updateFilter(type)`, `<template x-if="...">`.
- `admins/detail.html:36,122`: `showCVModal`, `activeTab`.
- `admins/edit_profile.html:15,156`: `#edit-profile-tabs` (`activeTab`) read via **`Alpine.$data(tabContainer).activeTab`**.

### 7.3 AJAX / Fetch Endpoints & Expected JSON Shapes
- `GET /users/api/jobs/` (`dashboard_users.html:454`) → `{ success: true, jobs: [{ id, title, company, experience_level, job_type, location, age_requirement, gender, ... }] }`
- `GET /users/api/validate-job/<id>/` (`dashboard_users.html:509`) → `{ valid: bool, message?: string }`
- `GET /users/api/validate-profile/` (`dashboard_users.html:525`) → `{ valid: bool, message?: string }`
- `POST /users/process-analysis/` (`users_uploadcv.html:280`) → `FormData(csrfmiddlewaretoken, cv_file, job_requirement)` → `{ success: bool, redirect_url?: string, error?: string }`
- `POST /users/change-password/` (`base_users.html:491`) → `FormData(old_password, new_password1, new_password2)` + `X-Requested-With` + `X-CSRFToken` → `{ success: bool, message?, error? }`
- `POST /users/submit-feedback/` (`base_users.html:539`) → `FormData(feedback_text, rating)` → `{ success: bool, error? }`
- `POST /admin-panel/notifications/mark-read/<id>/` (`notifications.html:74`) & `POST /admin-panel/notifications/mark-all-read/` (`notifications.html:90`) → `{ status: 'success' }`
- `POST /admin-panel/api/feedback/` (`base_admins.html:395`) → `FormData(feedback, rating)` → `{ success: bool }`

### 7.4 `<form method="post">` + `{% csrf_token %}` & Exact Field `name` Contracts
- **Auth:** `login.html:115` (`username`, `password`), `signup.html:90` (`full_name`, `email`, `gender`, `date_of_birth`, `password1`, `password2`), `admins_form.html:55` (`full_name`, `email`, `company_name`, `description`, `password1`, `password2`), logout `admins/base_admins.html:135,254` (`accounts:logout`).
- **Candidate:** `base_users.html:228` (`feedback_text`, `rating`), `base_users.html:398` (`old_password`, `new_password1`, `new_password2`), `users_uploadcv.html:53` (`cv_file`, `job_requirement`).
- **Admin Jobs (`form_add_jobs.html:20`, `form_edit_jobs.html:20`):** Exact POST field names required by `admins/views.py`: `posisi`, `devisi_perusahaan`, `gaji_nominal`, `gaji_jenis`, `pengalaman`, `active_duration`, `match_threshold`, `pekerjaan`, `gender`, `pendidikan`, `umur`, `lokasi`, `syarat`, `deskripsi`.
- **Admin Profile (`edit_profile.html:29`):** `full_name`, `email`, `password`, plus Django `company_core_form` (`company_name`, `description`, `address`) and `company_contact_form` (`website_url`, `contact_phone`, `whatsapp_number`).
- **Admin State-Mutating Forms:** `base_admins.html:189` (`notification_mark_all_read`), `base_admins.html:314` (`feedback`, `rating`), `jobs.html:111,133` (`job_toggle_status`, `job_delete`), `list_dashboard_admins.html:88,168,177,189` (`bulk_delete` with `filter`/`type`, `respond_cv`, `reject_cv`, `delete_user_cv`), `upload_cv.html:32` (`file`), `partials/cv_row.html:65` (`cv_delete`).

### 7.5 Django Context Processors & Custom Template Filters
- `users/context_processors.py:4` (`history_context`): injects `user_history` (latest 10 `UserCVAnalysis`).
- `admins/context_processors.py:5` (`notifications`): injects `unread_notifications`, `has_unread`, `user_notifications`, `unread_notifications_count`.
- `admins/templatetags/custom_filters.py`: `match_percentage_class`, `class_name_equals` (used in `partials/cv_row.html:3`), `greaterthan`, `get_item`.
