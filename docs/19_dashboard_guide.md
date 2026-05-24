# AIS-RTS Dashboard Guide

The AIS-RTS dashboard is a Next.js + TypeScript + Tailwind CSS frontend for monitoring multiple projects, resolving scope, and managing users.

## Starting the Dashboard

```bash
ais-rts dashboard              # Port 3000
ais-rts dashboard --port 8080  # Custom port
```

Or manually:
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## Authentication

**Demo credentials:**
- Admin: `15555555555` / `123456`
- User: `15555555556` / `123456`

Two-step login: enter phone → receive verification code → sign in.

## Pages

### Dashboard (`/`)
Multi-project monitoring with:
- Project selector tabs (switch between scanned projects)
- Per-project stat cards: Files, Symbols, Endpoints, Entities
- Proportional bars showing share of total across all projects
- "All Projects" table with status, file counts, last scan

### Scope Explorer (`/scope`)
Natural language query input → resolve scope via AIS-RTS graph:
- Enter a request like "refactor the auth layer"
- Shows resolved intent type and confidence
- Lists primary files with features and responsibilities

### User Management (`/users`)
Admin-only table with email, role, and verification status.

### Settings (`/settings`)
Placeholder for future configuration.

## API Proxy

The dashboard proxies `/api/ais-rts/*` to `localhost:8000` (the MCP server) via `next.config.js` rewrites. No CORS issues — everything goes through the Next.js dev server.

## Tech Stack

- **Next.js 14** — React framework
- **TypeScript** — Type safety
- **Tailwind CSS** — Utility-first styling
- **Lucide React** — Icon library
- **Next.js Rewrites** — API proxy