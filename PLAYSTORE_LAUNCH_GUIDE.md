# Google Play Store Launch Guide
## Personal Document Expiry Reminder System (DocExpiryHub)

This guide walks you through publishing this application to the **Google Play Store**. 

---

## What Has Already Been Configured in Your Project

Your project has been upgraded with all technical prerequisites demanded by Google Play Store policies:

1. ✅ **High-Resolution App Icons**: `static/icons/icon-512.png` and `static/icons/icon-192.png` created and configured.
2. ✅ **Web App Manifest**: `static/manifest.json` configured with `standalone` display, theme colors, and icons.
3. ✅ **Service Worker**: `static/sw.js` configured for offline capability and caching.
4. ✅ **Public Privacy Policy**: `/privacy-policy` route live and compliant with Google Play Data Disclosure rules.
5. ✅ **Account & Data Deletion Route**: `/account/delete` route implemented (Mandatory by Google Play since Dec 2023).
6. ✅ **Digital Asset Links**: `/.well-known/assetlinks.json` endpoint ready for full-screen Trusted Web Activity (TWA).
7. ✅ **Production WSGI Config**: `Procfile`, `render.yaml`, and `gunicorn` configured for 1-click cloud deployment.

---

## Step 1: Deploy Your App to get a Public HTTPS URL

Google Play Store apps require a public **HTTPS** URL (Play Store does not accept `localhost`). You can deploy this app for **free** on **Render.com**:

1. Push your project to a GitHub repository:
   ```bash
   git init
   git add .
   git commit -m "DocExpiryHub Play Store Ready"
   git remote add origin https://github.com/YOUR_USERNAME/expiry-tracker.git
   git branch -M main
   git push -u origin main
   ```
2. Go to **[Render.com](https://render.com/)** and sign in.
3. Click **New +** &rarr; **Web Service**.
4. Connect your GitHub repository.
5. Settings will auto-detect from `render.yaml`:
   - **Environment**: Python
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
6. Click **Deploy Web Service**.
7. In ~2 minutes, you will receive a public HTTPS URL, for example:  
   👉 `https://docexpiryhub.onrender.com`

---

## Step 2: Generate the Android App Bundle (`.aab`)

Using **PWABuilder** (free tool backed by Google and Microsoft):

1. Open **[PWABuilder.com](https://www.pwabuilder.com/)**.
2. Paste your live Render URL (e.g., `https://docexpiryhub.onrender.com`) and click **Start**.
3. PWABuilder will test your PWA and display a high score (Manifest, Service Worker, and Icons will all pass).
4. Click **Package for Stores** &rarr; Select **Google Play (Android)**.
5. In the configuration popup:
   - **Package ID**: `com.docexpiryhub.app`
   - **App Name**: `DocExpiryHub - Document Expiry Reminder`
   - **Short Name**: `DocExpiryHub`
   - **Display Mode**: `Standalone` or `Fullscreen`
   - **Signing Key**: Select *Generate New* (download and store your `.keystore` file safely!).
6. Click **Download Package**.
7. You will receive a `.zip` file containing:
   - `app-release-bundle.aab` &larr; **This is the exact file you upload to the Play Store!**
   - `assetlinks.json` &larr; Contains your SHA-256 fingerprint.

---

## Step 3: Link Digital Asset Links (Full-Screen Verification)

To remove the browser address bar inside your Android app:
1. Open the `assetlinks.json` from the PWABuilder package.
2. Copy the `sha256_cert_fingerprints` string into your `static/assetlinks.json`.
3. Commit and push the update to GitHub (Render auto-deploys).

---

## Step 4: Publish on Google Play Console

### 1. Developer Account
- Go to **[Google Play Console](https://play.google.com/console/)**.
- Pay the one-time $25 registration fee (if you haven't already).
- Verify your developer identity.

### 2. Create the Application
- Click **Create app**.
- **App name**: `DocExpiryHub - Document Expiry Reminder`
- **Default language**: English
- **App or Game**: App
- **Free or Paid**: Free
- Accept developer declarations and click **Create app**.

### 3. Store Listing Assets
- **Short description** (up to 80 chars):  
  `Track personal documents, monitor expiry dates, and receive timely alert reminders.`
- **Full description**:  
  `Personal Document Expiry Reminder System helps you organize and monitor important legal and personal documents including Passports, Driving Licences, Vehicle Insurance Policies, ID Cards, and Business Permits. With automated milestone reminders at 30 days, 7 days, 1 day, and on expiry day, you will never miss a renewal deadline again.`
- **App Icon**: Upload `static/icons/icon-512.png`.
- **Feature Graphic**: 1024 x 500 px banner image.
- **Phone Screenshots**: Take 2–4 screenshots of the Dashboard and All Documents pages.

### 4. Mandatory Google Policy Questionnaires
- **Privacy Policy URL**: `https://your-app.onrender.com/privacy-policy`
- **Account Deletion URL**: `https://your-app.onrender.com/account/delete`
- **Target Audience**: 18 and older.
- **Data Safety Form**:
  - *Data Collected*: Name, Email, Document metadata (names & dates).
  - *Data Encryption*: In transit over HTTPS.
  - *Account Deletion*: Users can delete their data in-app or via web.
- **Content Rating**: Complete questionnaire (Typically rated "Everyone / 3+").

### 5. Upload the Bundle & Launch
- Navigate to **Production** (or **Closed Testing** for new accounts).
- Click **Create new release**.
- Upload `app-release-bundle.aab`.
- Enter release notes (e.g., `v1.0.0 - Initial release of DocExpiryHub`).
- Click **Next** &rarr; **Save** &rarr; **Review Release** &rarr; **Submit for Review**.

Google will review your application within 2–7 business days, and once approved, it will be **live on the Google Play Store**!
