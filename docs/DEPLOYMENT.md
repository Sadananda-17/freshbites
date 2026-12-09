# Fresh Bites Gaming Zone — One-Click Public Deployment & Stall QR Guide

## 1. Easiest Public HTTPS Deployment (Render Blueprint — 1 Single URL!)

Because Django serves both the API (`/api/`), your UPI QR (`/media/`), AND the built React frontend (`frontend/dist`), you only need **ONE** free Render Blueprint:

1. Push this `FreshBites` folder to a **GitHub** repository (free account).
   ```powershell
   git init
   git add .
   git commit -m "Fresh Bites Gaming Zone production build"
   git branch -M main
   git remote add origin https://github.com/<YOUR_USERNAME>/freshbites-gaming-zone.git
   git push -u origin main
   ```
2. Sign in to **https://render.com** → **New +** → **Blueprint** → select your GitHub repo (`render.yaml` is detected automatically!).
3. Click **Apply**. Render automatically creates:
   - Your **PostgreSQL** production database (`freshbites-postgres`)
   - Your **HTTPS Web Service** (`freshbites-gaming-zone`) with automatic `migrate`, `seed_arcade`, `collectstatic`, and your Ashwini Shaliker UPI QR (`freshbites_upi_qr.jpg`).
4. In Render → **Environment**, copy your auto-generated `ADMIN_PASSWORD` (username `admin`) so you can log into `https://<your-app>.onrender.com/admin/login`.

*(Important: On Render free tier, disk storage resets on redeploy—so always keep your `freshbites_upi_qr.jpg` committed in `backend/media/qr_codes/` and take regular backups per [BACKUP_AND_RESTORE.md](./BACKUP_AND_RESTORE.md).)*

---

## 2. Generate Print-Ready Website QR (ONLY after live HTTPS URL works)

Once `https://<your-app>.onrender.com` opens cleanly on your phone, run:

```powershell
.\backend\.venv\Scripts\python.exe .\scripts\generate_website_qr.py https://<your-app>.onrender.com
```

This creates two print-ready files in `docs/website_qr/`:
- `freshbites_website_qr.png` (high-resolution PNG for posters/WhatsApp)
- `freshbites_website_qr.svg` (crisp vector SVG for flex banners/standees)
