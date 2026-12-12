# STYLEHUB — Google Play Store & Production Release Guide

## 1. Production Backend & MongoDB Atlas
1. Deploy `backend/` to a TLS-enabled host (Render, Railway, AWS ECS, Fly.io, or Cloud Run) with `MONGODB_URL` pointing to **MongoDB Atlas** (`mongodb+srv://...`).
2. Configure environment variables in production:
   - `APP_ENV=production`
   - `JWT_SECRET_KEY=<long-random-secret>`
   - `PAYMENT_GATEWAY_PROVIDER=razorpay` (or `stripe`)
   - `RAZORPAY_KEY_ID=rzp_live_...`
   - `RAZORPAY_KEY_SECRET=...`
   - `RAZORPAY_WEBHOOK_SECRET=...` (register `<YOUR_API_URL>/api/v1/payments/webhook` in Razorpay Dashboard)

## 2. Point Frontend Build to Production API
In `frontend/.env.production`:
```env
VITE_API_URL=https://api.yourdomain.com/api/v1
```
Then build and sync the Android project:
```powershell
cd "d:\ECOMMERCE USING MONGODB\frontend"
npm run android:sync
```

## 3. Generate Release Keystore & Signed `.aab` (Android App Bundle)
Google Play Store requires a signed `.aab` bundle (`versionCode >= 1`, `targetSdkVersion >= 34`):
1. Generate an upload keystore (once, store safely):
   ```powershell
   keytool -genkey -v -keystore stylehub-release.keystore -alias stylehub -keyalg RSA -keysize 2048 -validity 10000
   ```
2. Open `frontend/android` in **Android Studio** (`npm run android:open`).
3. Click **Build → Generate Signed Bundle / APK → Android App Bundle (`.aab`)**, select `stylehub-release.keystore`, and choose the `release` build variant.

## 4. Google Play Console Checklist
- **App ID:** `com.stylehub.ecommerce`
- **Account Deletion Compliance:** Implemented in-app (`Profile → Delete Account` calling `DELETE /api/v1/users/me`).
- **Privacy Policy & Terms:** Built into the app (`Profile → Privacy & Terms`); host the same policy at an HTTPS URL for Play Console Store Listing.
- **Permissions:** `INTERNET` (and optional `ACCESS_FINE_LOCATION` for Delivery Agent GPS dispatch).
