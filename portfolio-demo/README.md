# Expense Tracker — portfolio demo

Expense Tracker is a full-stack app for recording purchases and understanding spending against a budget. Users can manage expenses, search and export records, review spending charts, and set savings goals. It also includes account signup, login, and password reset.

## Dashboard screenshot

![Dashboard showing the fictional 2026 expenses](dashboard-demo-2026.png)

The screenshot shows the **This year** dashboard with the demo spending chart, category breakdown, budget, savings goal, and emergency fund.

## Project stack

| Layer | Tools and role |
| --- | --- |
| Frontend | React 19 and Vite 8 build the interface. React Router handles pages; Tailwind CSS and React Aria Components provide styling and accessible controls; Recharts draws the spending and category charts; Axios sends API requests. |
| Backend | Python and Flask provide the API. Flask-SQLAlchemy manages models, Flask-Migrate/Alembic manages schema changes, Marshmallow validates data, Flask-JWT-Extended handles sessions, Flask-Bcrypt hashes passwords, and Flask-Limiter applies rate limits. Waitress serves the production app. |
| Database | PostgreSQL 16 stores users, financial settings, expenses, and password-reset records. Docker Compose starts PostgreSQL for local development; the backend connects with `psycopg2-binary`. |

In local development, Vite forwards browser requests from `/api` to the Flask server. Flask reads and writes PostgreSQL through SQLAlchemy.

## Videos

Each clip has a visible cursor. MP4 and WebM versions contain the same sequence.

| Video | Feature shown | Files |
| --- | --- | --- |
| 01 — Authentication | Browse the login and two-step signup pages, create a demo account, sign in, request a password reset, set a new password, and return to login. | [MP4](videos/01-authentication.mp4) · [WebM](videos/01-authentication.webm) |
| 02 — Expense management | Add a purchase with an amount, category, date, and payment method; correct its amount; then delete it. | [MP4](videos/02-expense-management.mp4) · [WebM](videos/02-expense-management.webm) |
| 03 — Dashboard insights | Compare **This month** and **This year**. Hover spending bars for amounts, open the custom date picker without applying a range, scroll to the category and savings cards, and hover pie slices for category percentages. | [MP4](videos/03-dashboard-insights.mp4) · [WebM](videos/03-dashboard-insights.webm) |
| 04 — Search, filter, export | Search for grocery expenses, filter by category and the last three months, export the three matching rows as CSV, and clear the filters. | [MP4](videos/04-search-filter-export.mp4) · [WebM](videos/04-search-filter-export.webm) |
| 05 — Profile and budget settings | Update the monthly budget, savings goal, emergency fund target, and display currency; save and return to the overview. | [MP4](videos/05-profile-budget-settings.mp4) · [WebM](videos/05-profile-budget-settings.webm) |
| 06 — Credit installments | Add a £600 credit-card purchase in six installments and show its effect on the monthly dashboard. | [MP4](videos/06-credit-installments.mp4) · [WebM](videos/06-credit-installments.webm) |

## Demo data and recording method

The clips use [167 fictional expenses](data/expenses-2026.json): 15 on separate, evenly spaced dates in each month from January through November 2026, plus two dated 1–2 December 2026. Playwright drove Chrome, used a visible cursor overlay, and typed into the forms. FFmpeg produced the MP4 files; Playwright recorded the WebM files.

For the recordings, Playwright intercepted the app's `/api` requests and supplied isolated demo responses. The authentication clip used a test-only email and a dummy reset token; no reset email was sent. The expense fixture was not inserted into the local PostgreSQL database. The videos demonstrate the interface and its flows with fabricated data.

## Use in a React portfolio

Copy the `videos` folder into your portfolio's `public` folder. For example:

```jsx
<video controls muted playsInline preload="metadata" width="100%">
  <source src="/videos/03-dashboard-insights.webm" type="video/webm" />
  <source src="/videos/03-dashboard-insights.mp4" type="video/mp4" />
</video>
```

The MP4 source provides a fallback when WebM is unavailable.
