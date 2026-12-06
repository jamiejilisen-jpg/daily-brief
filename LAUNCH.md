# Launch guide: Wednesday and Thursday

Everything Claude could do is ready in the code. These are the steps only you can do.
Never paste keys or passwords into a chat; they go into GitHub or Apple directly.

---

## Wednesday (about 2 hours): accounts and keys

### 1. Paid Apps Agreement, bank and tax (45 min). Do this first: Apple takes a few days to check it.
1. Go to https://appstoreconnect.apple.com → **Business** (or "Agreements, Tax, and Banking").
2. Under **Paid Apps**, click **View and Agree to Terms** and accept.
3. **Bank account:** add your bank account (IBAN). Account holder name must match your Apple developer name.
4. **Tax forms:** fill in the **U.S. Form W-8BEN** (you are not a US person; country of residence: the Netherlands; the US–Netherlands tax treaty applies). Apple's form guides you through it.
5. Status shows **Processing** for a while, then **Active**.

### 2. App Store Small Business Program (10 min)
1. Go to https://developer.apple.com/app-store/small-business-program/ and click **Enroll**.
2. Fill in the form (you have no other apps and no associated developer accounts).
3. Result: Apple takes **15%** of subscription revenue instead of 30%.

### 3. Public contact email (10 min)
1. Create a separate address, for example `dailybrief.app@gmail.com`.
2. In GitHub: https://github.com/jamiejilisen-jpg/daily-brief/settings/variables/actions → **New repository variable**
   - Name: `CONTACT_EMAIL`
   - Value: the new address
3. The support, privacy and terms pages show it from the next edition on.

### 4. Gemini key for AI illustrations (10 min)
1. Go to https://aistudio.google.com and sign in with your Google account.
2. **Get API key → Create API key** (choose your existing Google Cloud project if asked).
3. AI Studio may ask you to set up billing for image models; image generation is not free (about $0.034 per image, roughly $1.80 a day).
4. In GitHub: https://github.com/jamiejilisen-jpg/daily-brief/settings/secrets/actions → **New repository secret**
   - Name: `GEMINI_API_KEY`
   - Value: the key
5. From the next edition, stories get AI illustrations instead of photos from news websites.

### 5. External timer, so editions arrive on time (20 min)
GitHub often starts scheduled runs late. cron-job.org (free) starts them on time instead.

**a. A GitHub token that can only start the workflow**
1. Go to https://github.com/settings/personal-access-tokens/new (fine-grained token).
2. Name: `daily-brief timer`. Expiration: 1 year (set a reminder to renew it).
3. Repository access: **Only select repositories** → `daily-brief`.
4. Permissions → Repository permissions → **Actions: Read and write**. Nothing else.
5. **Generate token** and copy it (you see it only once).

**b. The timer**
1. Create a free account at https://cron-job.org and click **Create cronjob**.
2. Title: `Daily Brief`. URL: `https://api.github.com/repos/jamiejilisen-jpg/daily-brief/actions/workflows/daily-edition.yml/dispatches`
3. Schedule: custom, at **05:30, 11:30 and 17:30**, time zone **Europe/Amsterdam**.
4. Advanced:
   - Request method: **POST**
   - Headers:
     - `Accept: application/vnd.github+json`
     - `Authorization: Bearer <your token>`
     - `X-GitHub-Api-Version: 2022-11-28`
   - Request body: `{"ref":"main","inputs":{"only_if_stale":"true"}}`
5. Save, then use **Test run**: GitHub's Actions tab should show a new "Daily edition" run. (It stops straight away if an edition was made in the last 100 minutes, so there are no double costs. GitHub's own schedule stays on as a backup.)

### 6. Decide (15 min) and send Claude
- Price: suggested **€3.99/month** and **€29.99/year**, with a **1-week free trial**.
- Free vs Premium: suggested free = latest edition and up to 5 saved stories; Premium = earlier editions, unlimited saved stories, choosing topics. (Already built this way; easy to change.)
- Send Claude: the contact email and any changes to the price or the free/Premium split.

---

## Thursday (about 2 hours): store and test

### 1. Test the new version on your iPhone (20 min)
```bash
cd ~/daily-brief && git pull && cd ios && xcodegen
```
In Xcode, select your iPhone and press ▶. Check: AI illustrations (if the key is set), the Premium page after the last story, Settings → Daily Brief Premium. (Buying does not work yet in this version; that is tested through TestFlight below.)

### 2. Create the subscriptions in App Store Connect (30 min)
App Store Connect → Apps → Daily Brief News → **Monetization → Subscriptions**.
1. **Create** a subscription group: `Daily Brief Premium`.
2. Add two subscriptions; the **Product IDs must be exactly these**:

| Reference name | Product ID | Duration |
|---|---|---|
| Premium Monthly | `com.jamiejilisen.dailybrief.premium.monthly` | 1 month |
| Premium Yearly | `com.jamiejilisen.dailybrief.premium.yearly` | 1 year |

3. For each: set the price, add the **Introductory Offer → Free → 1 week**, add a localization (Display name "Daily Brief Premium", description "Earlier editions, unlimited saves, choose topics.").
4. **Review screenshot:** after step 4 below, take a screenshot of the Premium screen in the TestFlight app and upload it here.

### 3. App Store listing (45 min)
Open `store/listing.md` in the repository and copy each part into App Store Connect → Distribution → iOS App 1.0:
- Subtitle, promotional text, description, keywords, support URL, copyright.
- **Screenshots:** on the Mac run `bash tools/screenshots.sh` from the `daily-brief` folder. Upload the PNGs from `store/screenshots/` under **iPhone 6.9" Display**.
- **App Privacy:** "No, we do not collect data from this app."
- **Age rating:** answers are in `store/listing.md`.
- **Pricing and Availability:** price "Free" (Premium is the subscription); availability: all countries except China mainland.
- **App Review Information:** contact details and the notes from `store/listing.md`.
- **Business → EU trader status:** declare yourself a trader. Apple shows your address, phone and email to EU users.

### 4. Upload and test buying (15 min)
1. Xcode, **Any iOS Device (arm64)** → **Product → Archive → Distribute App → App Store Connect → Upload**.
2. In TestFlight, add the new build to **me** and **Friends**.
3. Install it through the TestFlight app and buy Premium. TestFlight purchases are free test purchases and renew quickly (a month lasts minutes), so you can see renewals and expiry.

### 5. Submit (10 min)
When everything works: Distribution → iOS App 1.0 → add the build and both subscriptions → **Add for Review → Submit**. Review usually takes 1–2 days.
