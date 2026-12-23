# SealedPaper frontend (core)

## Setup (Node 20+)
Linux: `cp .env.example .env && npm install && npm test && npm run dev`

Windows (PowerShell): `Copy-Item .env.example .env; npm install; npm test; npm run dev`

Dependencies have not been installed, type-checked, built or tested yet.

## Backend contract
Taken from the Account 10 code: `/forensics/investigations` (list, upload, `{id}/status`,
`{id}/analyse`, `{id}/findings`, `{id}/reports`) and `/forensics/reports/{id}`.
Roles: `investigator`, `auditor`.

**Assumed, confirm against Account 2 and your event service:**
- `POST /auth/login {email,password}` returns tokens, or `{mfa_required, mfa_token}`
- `POST /auth/mfa/verify {mfa_token,code}`, `/auth/refresh {refresh_token}`, `/auth/logout`
- `GET /auth/me` returns `{id, roles}`
- WebSocket: first client message `{type:"auth",token}`; events are `{type: string, ...}`.
  The Account 10 module publishes no events and has no WebSocket endpoint.

The backend must allow this origin through CORS (Account 10's standalone app does not).

## Not included
Dashboard statistics and charts, question banks, generation, PDF release, distribution,
blockchain dashboard (Accounts 3 to 9 contracts were not provided), registration, password
reset, toasts, icons, and tests for forms, uploads and workflows.
