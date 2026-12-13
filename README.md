# SyncSchedule

A two-account, real-time employee/manager scheduling application. Both people can manage their own schedule and view the other person's schedule. Editing permissions are enforced by the Flask API.

## Features
- Separate employee and manager logins
- Personal schedule CRUD (create, view, update, delete)
- View-only access to the other person's schedule
- Real-time cross-desktop updates using Flask-SocketIO
- Prevents overlapping entries for the same user
- Availability states: Available, Busy, Meeting
- Markdown notes preview and Markdown export
- SQLite database created automatically; sample demo records included

## Demo login
| Role | Email | Password |
|---|---|---|
| Employee | employee@syncschedule.demo | Employee@123 |
| Manager | manager@syncschedule.demo | Manager@123 |

Change demo passwords before using this beyond a classroom demonstration.

## Requirements
- Python 3.10+
- Node.js 18+ and npm

## Run on Windows (two terminals)

### Terminal 1 — backend
```powershell
cd SyncSchedule
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
py app.py
```
Backend: http://127.0.0.1:5000

### Terminal 2 — frontend
```powershell
cd SyncSchedule\frontend
npm install
npm run dev
```
Frontend: http://localhost:5173

Open the frontend in two separate browsers or devices on the same network. Sign in as Employee on one and Manager on the other. Add/edit/delete a schedule item and watch the other browser update automatically. For two physical desktops, use the backend host's LAN IP and update the Vite proxy and CORS/Socket.IO allowed origins accordingly.

## Five-step build approach (adapted from the supplied lab PPT)
1. **Schedule API:** Flask endpoints for login, viewing schedules, and creating/updating/deleting own entries.
2. **React interface:** login, dashboard, personal calendar, other person's view, schedule form.
3. **Live sync:** Socket.IO broadcasts schedule changes; both connected clients reload the shared data without manual refresh.
4. **Markdown preview:** notes can be written in Markdown and previewed in the dashboard.
5. **Export:** export the selected schedule as a Markdown file; CSV export endpoint is also available at `/api/export.csv?owner=me` or `owner=other`.

## Security and scope notes
- Passwords are stored as Werkzeug password hashes, not plain text.
- Session cookies are HTTP-only.
- A user can modify or delete only their own schedule entries; the other person's schedule is read-only.
- This is a classroom/demo starter. For production, use HTTPS, a strong SECRET_KEY, secure cookie settings, database migrations, rate limiting, audit logs, and a proper deployment server.
- Current scope is exactly one employee and one manager. The database schema supports role-based records, but the interface is intentionally designed for a two-person pair.


## Deploy on Render (single service)
This repository includes a multi-stage `Dockerfile`. It builds the React frontend and serves it from Flask on the same origin, so API requests and Socket.IO use the same public URL.

1. Push the project to GitHub.
2. In Render choose **New → Web Service**, connect the repository, and select the `main` branch.
3. Set **Language/Runtime: Docker** and Dockerfile path `./Dockerfile`.
4. Set environment variable `SECRET_KEY` to a long random value.
5. Click **Create Web Service**. Render builds the frontend and backend together.
6. Open the generated `https://....onrender.com` URL.

For persistent SQLite data, attach a Render persistent disk mounted at `/var/data` (available on eligible paid plans) and set `DB_PATH=/var/data/syncschedule.db`. Without persistent storage, SQLite data on the service filesystem may be lost on redeploy/replacement. Free Render web services can spin down after inactivity, so the first request after idle may take time to wake up. See Render's current documentation for plan and disk availability.
