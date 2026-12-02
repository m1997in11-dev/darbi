# Current status — V0.9.1 Android local test APKs built

Both test APKs compiled and passed APK signature/manifest checks in [GitHub Actions #2](https://github.com/m1997in11-dev/darbi/actions/runs/46918840418), with 113/113 automated tests. Download the two Artifacts from that run. Actual Android device tests and public production deployment remain pending. See [the same-phone Termux test guide](PHONE-TEST.md) for a disposable seeded local demo. The sections below describe earlier development history, not the current APK build status.

# Darbi V0.9.1 — Android preview build preparation

**Development only. No APK has been built, no live server is deployed, and no production signing key is included.** The two independent Android IDs remain `com.darbi.driver` and `com.darbi.customer`; version 0.9.1 / versionCode 10. Keep all customer, identity, finance and location data fictitious. The shared server is deliberately restricted to loopback.

## تشغيل المشروع وتجهيز APK
1. أنشئ مستودع GitHub باسم `darbi` (عام وفق قرار صاحب المشروع)، ثم ارفع محتويات هذا المجلد أو ادفع المستودع المحلي إليه. لا ترفع ملفات قواعد البيانات أو المفاتيح أو وثائق المستخدمين. لا توجد مفاتيح إنتاج في هذه الحزمة.
2. من تبويب Actions اختر **Darbi local test APKs** ثم **Run workflow**. الإجراء يدوي ولا ينشر التطبيقين. استخدمه فقط ضمن رصيد GitHub Actions المتاح لحسابك؛ قد تُحتسب دقائق البناء على حسب الخطة. بعد نجاح البناء تظهر حزمتان منفصلتان تحت Artifacts. لم يجر تشغيل هذا الإجراء فعلياً بعد.
3. يبني `scripts/build-preview.sh driver|customer` حزمة APK مستقلة باستخدام Expo prebuild وGradle على جهاز Linux مزود بـ Node 22 وJDK 17 وAndroid SDK/NDK وأدوات التحقق، بشرط `DARBI_BUILD_TEST_ONLY=1`. لا يحتاج إلى Expo Cloud. استخدم نسخة عمل جديدة لكل بناء. تحقق من توقيع الاختبار ومعرف التطبيق والإصدار والصلاحيات قبل تسليم الناتج. مفتاح التوقيع مؤقت لكل بناء؛ قد يتطلب تحديث نسخة مثبتة حذفها أولاً، مما يمحو بياناتها المحلية. ليس مفتاحاً للنشر.
4. شغل `python3 server/app.py` على حاسوب التطوير. صِل هاتف الاختبار بواسطة USB debugging ثم `adb reverse tcp:8765 tcp:8765`. ثبت APK الخاص بالسائق والعميل باستخدام `adb install <file.apk>`. استخدم البيانات الوهمية والرموز المطبوعة في الطرفية فقط. لا تعرض الخادم عبر الإنترنت. ملفات APK غير متاحة حتى ينجح البناء الفعلي.
5. اختبر التسجيل والاعتماد ونشر رحلة والحجز والتتبع والدعم والعمولات والنقاط عبر التطبيقين. لا توجد خدمة حقيقية لإرسال OTP أو الدفع أو الخرائط أو الإشعارات الخارجية.

## نسخ قاعدة البيانات احتياطياً واستعادتها
من مجلد المشروع، بعد إنشاء مجلد خاص للنسخ الاحتياطية:

```bash
mkdir -p backups
python3 server/backup.py backup server/data/darbi.sqlite3 backups/backup.sqlite3
python3 server/backup.py restore backups/backup.sqlite3 backups/restored.sqlite3
DARBI_DB=backups/restored.sqlite3 python3 server/app.py
```

النسخ يستخدم واجهة SQLite للنسخ المتسق وفحص سلامة القاعدة وعلاقاتها، ويرفض الكتابة فوق ملف موجود. الاستعادة إلى ملف جديد تلغي جلسات الدخول ورموز OTP ومشاركة الموقع وتوقف حالة توفر السائقين. أوقف الخادم الأصلي قبل استخدام قاعدة مستعادة. النسخ غير مشفرة؛ تحفظ محلياً في مكان خاص ولا ترفع إلى GitHub.

## التحقق
- 12 Node + 99 Python = 111 successful automated tests, including 10 added policy/backup tests.
- Three browser flows passed using offline or in-process Store transport. The separate real HTTP browser navigation was blocked by the sandbox administrator; direct HTTP API tests pass. Android native build and device tests remain unexecuted.
- No npm registry connectivity or Android SDK available in this environment. GitHub build workflow, actual Expo prebuild and APK signing are unverified until run in a suitable environment. Production EAS builds remain intentionally blocked.
- References: https://docs.expo.dev/guides/local-app-production/ and https://developer.android.com/tools/apkanalyzer .

## Previous release notes

# Darbi V0.9.0 — local security and release-readiness update

**Development prototype only. Do not enter real identity documents, passenger locations or financial records.** Two independent Expo 54 apps retain Android package IDs `com.darbi.driver` and `com.darbi.customer`; both use version 0.9.0 / versionCode 9. The shared Python/SQLite server binds to loopback only. No APK or AAB was built.

## V0.9 changes
- Hardened the local HTTP boundary: allowed loopback Host/Origin, rejection of cross-site requests, duplicate JSON fields, non-finite JSON constants, unsupported transfer encodings, oversized payloads and malformed authorization headers. Added bounded concurrent connections and socket timeouts, cache restrictions, frame protection and server-generated script-hash CSP. The HTML still has its original meta CSP; the HTTP header adds a stricter policy. Actual Chromium loopback page loading is blocked by this environment; the stricter policy needs browser/device validation.
- Added browser API timeouts and native bridge callback expiry. No automatic retries of bookings or other writes; check the current state after a timeout before repeating an operation. Native navigation and bridge origin are restricted; mixed content is disabled. The native driver wrapper no longer silently opens the offline demonstration when the API is disabled.
- Restored the customer rewards administration panel from the V0.8 ZIP after discovering the mounted working copy was missing it.
- Configured explicit EAS preview profiles and loopback-only Android network policy plugins; production EAS builds intentionally fail the pre-install guard. These config plugins have passed JavaScript syntax checks, but Expo prebuild, Gradle, signing and on-device networking have not been run. No claim of a successful build.
- Original brand, booking rules, driver/customer points, finance rules and APIs retained. Interface remains primarily Arabic; full English localization, journey requests/offers, push notifications, production maps and real payment/redemption workflows are not complete.

## Test locally
1. Run `python3 server/app.py` from the root. Open the printed localhost address, `/customer` and `/admin`. Use generated admin key, local test OTPs and fictitious data.
2. Run `npm test` and `npm run test:server` (or direct Node/Python commands). Browser tests additionally require Playwright and Chromium. The three browser flow scripts use either offline UI or in-process Store transport. The separate `test/http_browser_smoke.py` is a real HTTP browser check and was blocked by the environment; rerun outside the sandbox.
3. Before Android preview: on a development computer with npm access, run `npm install` separately at root and in `customer/`, then use an Expo/EAS account and `eas build --platform android --profile preview` separately in each project. Confirm the generated native manifest/network security policy and signing. Connect a test phone via USB debugging and `adb reverse tcp:8765 tcp:8765` to access the running local server; use a trusted test device only. The preview is not designed to work over the public internet. Build hooks require explicit preview profile/env flags; production is intentionally blocked. Do not share real data or distribute as a live transport service.

## Remaining release blockers
- Real OTP provider, HTTPS hosting, independently authenticated admin roles and audit controls, proper document storage/validation, retention/deletion, production data protection, provider integrations, payment/refund accounting, real navigation, external push notifications, background behavior and full English localization.
- Actual Expo dependency installation, native build, APK signing/device testing and real browser HTTP end-to-end testing.
- Applicable domestic and cross-border passenger transport permits, insurance and operational safety procedures.

## Previous release history (V0.8 and earlier)

# Darbi V0.8.0 — two apps, one local development server

This is an **offline/local development prototype, not a production transport service**. Use fictitious identities, photos and payments only. No APK was built. The native wrapper requires Expo 54 and its packages to be installed on an environment with npm access. There is no deployed service, real OTP delivery, payment processor or navigation provider.

## Layout
- Root: existing Darbi Driver project, Android package `com.darbi.driver`, version 0.8.0.
- `customer/`: independent Darbi customer Expo project, Android package `com.darbi.customer`, version 0.8.0.
- `server/`: shared Python/SQLite development API; no external Python dependencies for running it. Existing V0.7 database is migrated additively on startup; take a backup first. No test database or secret is included.
- `screenshots/`: captures of synthetic test data. `test-results.txt`: actual test logs.

## Start on a development computer
From the archive root, run `python3 server/app.py`. Use the terminal's random admin key and locally printed OTPs. Open `http://127.0.0.1:8765/` (driver), `/customer` (new customer app), `/admin` (admin); `/customer-test` is retained for regression testing. The app pages require the API, so opening the customer HTML directly as a file does not enable booking. Use two distinct fictional phone numbers. Approve a driver and vehicle in admin, create a future trip, and search it in the customer app.

For native development, install dependencies separately in the root and in `customer/`. Use `adb reverse tcp:8765 tcp:8765` with a connected development Android device, and set `EXPO_PUBLIC_DARBI_LOCAL_SERVER=1` before starting the respective Expo development server. HTTP cleartext/Android permissions, WebView behavior and native signing have **not** been verified. Release builds intentionally do not enable the local development API bridge. Do not deploy this Python server to the public internet.

## Customer functionality
Phone OTP (terminal only), local/international route and date filters, shared/private trip filtering, passenger count, sort by departure or rating (no cross-currency price comparison), safe public vehicle data, numbered seat selection, total fare, confirmed booking/cancellation, booking history, last shared coordinates, text chat with image viewing, in-app notifications, profile, support, rating submission and report, reward balance and referral code. Numbered seats are an allocation grid, not an actual vehicle layout. Departure dates are dates of the originating trip; intermediate-stop times are not known. Seat prices cover the full trip even with intermediate stops. A customer cannot book their own published trip. Electronic checkout remains a simulation; no payment is collected.

## V0.8 reward policy (provisional, not monetary)
100 points per verified completed domestic booking; 300 per verified completed international booking; extra 200 once for the first verified completed booking. One award per booking, not per seat. A referrer receives 250 points once the referred account completes its first verified booking. A referral is accepted only once, before any booking, from an older account; no self-referrals. Balances are computed from server-side completed/verified records and cannot be set by clients. Membership thresholds 1,000 / 5,000 / 10,000. Admin can view the latest 200 customer profiles and balances. Redemption, discounts, expiry, signup/rating bonuses, reward policy administration and refunds/reversal workflows are not implemented. Do not give these points financial value until a proper, auditable ledger and reversal policy have been implemented. Referral abuse detection beyond the basic constraints remains future work.

## Test and remaining work
`python3 -m unittest discover -s server -p 'test_*.py' -v` (79 distinct Python tests); `node --test test/*.test.cjs` (12 tests). Browser tests use Playwright and Chromium: `python test/browser_test.py`, `python test/connected_browser_test.py`, `python test/customer_browser_test.py`. The connected browser tests use in-process test transport, not a deployed HTTP service. Native Android tests, true GPS, background push, production OTP, data storage, security review, payment/refund processing, actual route maps, accessibility, bilingual UI, network load, releases and licensing are remaining work. The earlier driver request-offer demo is not a connected real offer marketplace. The customer app does not yet submit attachments or generate scannable QR tickets.

---
## Historical notes (V0.1–V0.7)
# Darbi Driver V0.7.0 — local development prototype

## V0.7: Mutual ratings, reputation and driver rewards

- A completed booking on a completed trip is required for both parties to submit a rating. Each participant may rate the other once per booking; the database enforces a unique booking/author pair and transactional writes prevent concurrent duplicates. Cancelled, no-show, active and future bookings are excluded. The driver gives an overall score; the customer gives overall, cleanliness, comfort and punctuality scores, each 1–5. Optional comments are limited to 500 characters. Ratings cannot be edited by their authors. Users see only their own received/sent reviews; received reviews do not expose account identifiers. This is not a guarantee of anonymity or protection from inference. Customer trip listings show the driver's visible overall average, review count and distinguished-driver flag, never the review text or passenger account. The average uses visible overall ratings, not an average of the category scores. Unrated drivers have null averages (not zero stars).
- The recipient may report a received visible rating once. Admin can hide or restore ratings with a reason and close or dismiss reports with a recorded decision. Hidden reviews no longer count toward averages or the distinguished badge. Reports themselves do not automatically hide reviews. Admin moderation and report resolution are audited. Ratings remain subject to manual review; a coordinated fake completed booking or fake admin collection could still influence the scores. There is no independent proof-of-travel, fraud detection, dispute appeal or production trust-and-safety system. The most recent 100 eligible/received/sent items and 200 admin reviews/reports are displayed without pagination; aggregates use all visible reviews.
- Provisional driver-only rewards: 20 non-monetary points per distinct completed trip having at least one completed booking with a recorded finance verification. Computed from the existing database, not a withdrawable balance. Multiple paid bookings or repeat refreshes do not multiply the points. Bronze starts at 0 verified trips; silver at 10; gold at 30. Distinguished driver requires current approval, at least 10 verified trips, 10 visible customer ratings and an overall average of at least 4.8. Levels, points and thresholds are provisional hard-coded rules; no redemption, monetary conversion, driver reward payout, reward policy editor, or customer loyalty points yet. The distinction is automatically re-evaluated from the database, including moderation and suspension. Verified historical trips qualify retroactively under the provisional policy; legacy bookings without a finance record do not qualify. Performance counts include completed seats, not necessarily unique people. Punctuality is passenger-reported rather than GPS-measured.
- Driver UI: open تقييماتي ومكافآتي from the dashboard, or التقييمات from profile; update to see reputation, scores, verified trip count, points, eligible bookings and reviews. Customer test page: عرض تقييماتي. Admin: عرض التقييمات والبلاغات. The standalone disconnected preview remains an earlier demo; use the connected local server to exercise V0.7. The passenger application is not yet built.
- Verification: 12 Node unit tests + 70 Python server tests (10 new ratings tests) and two browser flows pass, including mutual reviews, verified points, reporting, moderation and report closure. The browser integration uses an in-process Store transport; it is not a real HTTP/Android integration test. Screenshots use synthetic test data. No APK, cloud hosting, live payments or SMS/OTP service. Back up the local SQLite database before migrating; new tables are created without rewriting existing records.

### Next — V0.8
Separate customer application with shared APIs, booking, customer-specific loyalty points, and referral functionality. Customer point rules and the reward liability/redemption policy need explicit review before real operations.

## V0.6: Driver finance and wallet (local simulation only)

- SAR and YER are independent; no exchange-rate conversion. Amounts are stored as integer hundredths, matching the existing booking price precision, with commission rounded half up per booking. The provisional commission is 10% per currency and is editable by the admin in basis points (100 basis points = 1%). It is frozen at booking creation, so policy edits do not retroactively change fees.
- Each new booking has a selected payment method (cash by default for backward compatibility; electronic is simulated), gross, fee, and verification state. Nothing is treated as earned until the booking is completed AND admin records a manual collection confirmation for the exact booked amount and a unique reference. Canceled/no-show bookings cannot be confirmed. Older bookings without finance records are excluded and flagged for manual reconciliation, not automatically credited.
- Confirmed cash is money received directly by the driver, not an electronic wallet deposit. Cash commission becomes payable by the driver. Admin can record full or partial commission settlements. Electronic confirmed net amounts form the simulated wallet; pending payout requests reserve amounts atomically. A driver with outstanding cash commission in a currency cannot request or complete a payout in that currency. Rejection releases the reservation; admin can manually record a paid status using a unique reference. No actual transfer is initiated. A suspended driver cannot request or receive a recorded payout until reapproved. All financial writes are transactional and audit logged; reference uniqueness covers confirmations, payouts and commission settlements.
- The driver wallet shows currency-specific gross, fee, net, confirmed cash, debt, settlement, pending and upcoming amounts, electronic balance, reservations, withdrawals, daily/weekly/monthly summaries by collection verification timestamp (UTC+3; week starts Monday), and booking/payout/settlement history. The admin panel includes commission settings, collection verification, commission settlements and payout processing. No automatic refunds, adjustments, chargebacks, partial collection, real provider reconciliation, bank account enrollment, export, pagination or full double-entry general ledger. The demo must not be used for live financial records or real money.

### Test the local workflow
Run `python3 server/app.py`, then open the driver UI, `/customer-test` and `/admin` using the printed localhost address. Use fictitious data. Register and approve a driver and vehicle, publish a trip, book using the customer test page (choose electronic for the wallet flow), start, board and finish the trip. In admin, click عرض الحسابات المالية, confirm the completed booking using a synthetic reference, then open/update أرباحي in the driver app. Request a simulated payout and record or reject it in admin. Cash booking confirmations create commission debt instead of electronic credit. Existing local SQLite databases gain the new tables without rewriting old records; back up any local test database first.

### Verification
12 Node tests + 60 Python tests (12 new finance tests), and both browser flows pass. The connected browser uses the real SQLite store through an in-process test transport, not actual HTTP or Android. See `test-results.txt`. The APK and production services remain unbuilt/unconnected. The standalone preview remains a disconnected demo; use the local server to test new financial features.

### Historical next step — V0.7 (implemented above)

## V0.5: Communications and notifications
- The SQLite schema migrates in place using CREATE TABLE IF NOT EXISTS. Booking chats are scoped to the booked passenger account and trip driver; active confirmed/boarded bookings permit sending only while the trip and approvals are operational. Cancelled, finished and suspended trips remain readable by their participants but not writable. Admin cannot read private booking chats in this version.
- Text (2,000 characters) and one optional PNG/JPEG/WebP image (up to 2 MiB) per message; images are retrieved separately with authorization. Other files, voice calls and audio are not supported. Existing image validation checks MIME and magic bytes, not complete decoding, metadata sanitization or malware scanning; real data is prohibited.
- Notifications for approval reviews, booking creation/cancellation, trip cancellation/start/completion, new messages and support replies/closure. Events are written in the same SQLite transaction as their triggering action, with per-account unique event keys and per-account read state. Reminder notifications are generated on foreground sync up to two hours before the scheduled departure; one per eligible account/trip. Driver badge polls every 20 seconds while the page is visible, syncing reminders at most once a minute. The test customer can sync by opening/refreshing notifications. No push, SMS, background scheduler or delivery guarantee. Conversation refresh is manual, not WebSocket realtime. No alert sound or native notification permission.
- Users can create support tickets and exchange text/images with admin; at most five open tickets per account. Only admin can close a ticket; closed tickets become read-only. Admin uses the existing local admin key, not a production role system. Up to 30 messages per sender per minute; latest 100 messages/items per view; pagination, retention/deletion controls, spam/moderation and reporting are not implemented.
- Driver has a notification bell, chat and support screens, including support for pending/rejected drivers. Test customer and admin pages include corresponding workflows. The separate passenger app is not built yet. The offline preview retains the earlier demonstration mode; new communication screens need the connected local server. No actual payment, production authentication, cloud hosting or Android binary.

### Local use and tests
```sh
python3 server/app.py
```
Open the driver page, `/customer-test` and `/admin` at the printed local address. Use fictitious test data, OTP from the terminal, and the local admin key. Use the same account registration/approval and booking process as V0.4. The bell and communication tiles appear after logging in; the admin support panel accepts and replies to tickets. Do not expose the server or use real personal information. Existing Android development bridge allowlist includes the new endpoints, but Android build/device behavior is untested.

```sh
node --test test/*.test.cjs
python3 -m unittest discover -s server -p 'test_*.py' -v
python3 test/browser_test.py
python3 test/connected_browser_test.py
```
12 Node tests and 48 Python tests (10 new communication tests); both browser flows use synthetic data, the connected flow uses an in-process transport, not real network navigation. See test-results.txt. No production deployment.

## Original V0.6 plan (historical)
Wallet and accounting: separate currency ledgers, commission snapshots, recorded payment states and refunds, settlements and audit. Do not represent an unpaid booking as earned or withdrawable revenue. Production payment provider integration is separate.

---

# Darbi Driver V0.4.0 — local development prototype

## V0.4: Trip location sharing
- A running trip with approved driver, vehicle and applicable permit can start location sharing only after explicit driver consent. A confirmed or boarded passenger may read only the tracking endpoint for their own booking. Admin is authorized separately. No public share link or background location permission.
- Driver screen sends a new foreground GPS position about every 20 seconds; exits, stop and native app background events attempt to revoke sharing immediately. The last fix is hidden by the server at 120 seconds if not refreshed. A network failure can delay revocation until that deadline. Finished trips, logout and administrative review changes remove the active record. Only the last position is retained; stale rows are deleted on subsequent successful writes. Separate legacy one-time work/registration location remains distinct.
- Optional destination coordinates and booking pickup/drop-off coordinates are manually provided. The screen shows an illustrative coordinate grid and great-circle distance, not a street map, routing, real traffic ETA or navigation. The destination coordinates are not verified against the city name. Arrival time is scheduled, not predicted.
- The customer test page and admin page display the authorized current position with refresh/expiry; this is not the official passenger app. No real SMS, public deployment, payment or Android binary is included.
- Browser integration uses an in-process transport and synthetic GPS, including simulated native background and clock advancement. Physical Android GPS, real HTTP end-to-end and release builds remain unverified. This development server must stay local; never use real identities, phone numbers or trip locations.

### Run (local test)
```sh
python3 server/app.py
```
Open the local address printed by the server, `/admin` and `/customer-test`; use the development admin key and OTP printed in the terminal. See the earlier version instructions below for setup.

### Test
```sh
node --test test/*.test.cjs
python3 -m unittest discover -s server -p 'test_*.py' -v
python3 test/browser_test.py
python3 test/connected_browser_test.py
```
The browser tests require Python Playwright, Pillow and Chromium. The last suite uses mocked transport/GPS rather than a physical phone. Expo release builds still require installing the declared npm dependencies and configuring the build environment.

---

## Earlier development notes (V0.3 and before)
# دربي للسائقين | Darbi Driver — V0.3.0

## حالة الإصدار
واجهة عربية RTL وهوية بترولية وبرتقالية وبيضاء، مع تطبيق Android تجريبي (Expo 54 / WebView)، وخادم تطوير Python وSQLite مستقل، ولوحة إدارة ويب لمراجعة السائقين. التطبيق الآخر للعملاء غير مبني بعد؛ أضيف مختبر حجوزات ويب محلي لاختبار التكامل.

**للتطوير المحلي فقط. لا تستخدم بيانات أو وثائق حقيقية، ولا تعرض الخادم على الإنترنت.** لا يوجد مزود رسائل OTP حقيقي أو TLS أو تشفير للملفات في قاعدة البيانات أو نظام إنتاجي لإدارة صلاحيات عدة موظفين. اعتماد الاختبار لا يعادل تصريح نقل رسمياً.

## تشغيل الخادم واللوحة (Python 3.10+)
لا يحتاج الخادم إلى حزم خارجية. من مجلد المشروع:

```bash
python3 server/app.py
```

- افتح `http://127.0.0.1:8765/` لواجهة السائق المتصلة.
- افتح `http://127.0.0.1:8765/admin` في متصفح/تبويب آخر للوحة الإدارة. مفتاح الإدارة العشوائي يظهر في الطرفية عند التشغيل. يمكن تحديد مفتاح تطوير بطول 24 حرفاً على الأقل عبر `DARBI_ADMIN_KEY`؛ لا تضعه في Git.
- سجل برقم اختباري وهمي؛ رمز OTP يظهر في الطرفية، وليس على الهاتف. عمره خمس دقائق، خمس محاولات، وفاصل 60 ثانية لإعادة الطلب.
- أكمل البيانات وارفع 3 صور وهمية للسائق و5 صور للمركبة (PNG/JPEG/WebP، حتى 2 MB للصورة).
- بعد إرسال الطلب، راجع الوثائق في لوحة الإدارة، واعتمد السائق والمركبة على نحو مستقل. يمكن تسجيل أسباب الرفض أو الإيقاف وتعيين تصريح دولي اختباري.
- اضغط تحديث حالة الطلب في واجهة السائق. تبقى البيانات في قاعدة SQLite المحلية حتى بعد إعادة تشغيل الخادم. زر توفر السائق يتطلب سائقاً ومركبة معتمدين.
- الموقع اختياري، تحديد لمرة واحدة ويمكن مسح موقع العمل. لا يوجد تتبع في الخلفية.
- البيانات في `server/data/darbi.sqlite3` افتراضياً (غير مدرجة في ZIP/Git). يمكن تعيين `DARBI_DB` لمسار آخر و`DARBI_PORT` لمنفذ آخر للمتصفح. خادم HTTP يستمع على loopback فقط.

## المعاينة دون خادم
افتح `preview.html` بمتصفح يدعم JavaScript. يحتفظ بالوضع التجريبي V0.1: تسجيل محلي، حساب وهمي، إضافة رحلات، عروض وتجربة الواجهات. لا بيانات دائمة ولا حجز فعلي. لا يمكن لوضع العرض المحلي اعتماد أي حساب في قاعدة البيانات.

## Android
النسخة الأصلية لا تزال في مرحلة التطوير. للتجربة بعد تثبيت الحزم:

```bash
npm install
npx expo install --fix
npm run build:ui
npx expo start
```

تم إضافة جسر API مخصص **لوضع التطوير فقط**، يمكن تجربة ربط جهاز Android عبر USB بالكمبيوتر المشغل للخادم:

```bash
adb reverse tcp:8765 tcp:8765
EXPO_PUBLIC_DARBI_LOCAL_SERVER=1 npx expo start
```

قد يلزم إعداد شبكة HTTP المحلية في بناء التطوير على Android. هذا المسار لم يختبر على جهاز حقيقي؛ لا تشغله على الإنترنت. إصدار الإنتاج لا يسمح بهذا الجسر ويظل نموذجاً محلياً، لذا لا تنشره. لم يتم تثبيت الحزم أو تشغيل EAS أو إنتاج APK. معرف `com.darbi.driver` مؤقت. لا يوجد رابط تثبيت APK.

## ما تم تنفيذه
- API للجلسات والتحقق المحلي من رقم الهاتف، والتسجيل، والمركبات، وحالة العمل، والموقع.
- SQLite بعلاقات بين الحساب والسائق والمركبة والوثائق وسجل المراجعة.
- صلاحية الإدارة مستقلة عن جلسة السائق؛ لا يستطيع السائق تعديل حالة اعتماده أو تصريح المركبة. يتحقق الخادم من تطابق الهاتف ومنع تكرار اللوحات ضمن الدولة. تخزن اللوحة الوثائق داخل قاعدة البيانات التجريبية. رموز OTP محمية بـ HMAC في الذاكرة/قاعدة البيانات، وتخزن بصمات الجلسات بدلاً من رموزها الأصلية.
- واجهة متصلة تحفظ الطلبات، ولوحة مراجعة عربية، وسجل قرارات، وتحديث حالة الطلب يدوياً. إعادة تقديم الطلب المرفوض وتعديل الوثائق بعد المراجعة مؤجلان.
- نشر الرحلات المجدولة في SQLite والتحقق من السائق والمركبة والتصريح الدولي، وقت المغادرة والوصول، السعة، السعر والعملة، والمحطات الوسيطة. جميع المواعيد بتوقيت UTC+3. يمنع النظام تداخل الرحلات المجدولة للسائق أو المركبة.
- حجز مقاعد من حساب عميل اختباري منفصل، بسعر المقعد أو كامل المركبة للحجز الخاص. المعاملة الذرية وقيد UNIQUE على رقم المقعد يمنعان بيعه مرتين. حجز المقعد يشغل المقعد طوال المسار حتى لو كان الصعود والنزول بين محطتين؛ لا توجد إعادة بيع حسب المقطع. رقم المقعد مجرد رقم وليس مخططاً واقعياً للمركبة.
- بدء الرحلة، تسجيل صعود الراكب أو عدم حضوره، إنهاء الرحلة، إلغاء الرحلة المجدولة وإلغاء حجوزاتها، وإلغاء الحجز قبل البدء. تعرض لوحة الإدارة الرحلات والإشغال ويمكنها إلغاء رحلة مجدولة. عند إيقاف السائق أو سحب الاعتماد، تختفي الرحلة من قائمة العملاء ويمنع بدء الرحلة؛ على الإدارة معالجة الحجوزات القائمة. لا توجد إشعارات أو تسويات أو مدفوعات فعلية.
- لعمل اختبار شامل، افتح `http://127.0.0.1:8765/customer-test`، وسجل برقم وهمي آخر. أنشئ رحلة من حساب سائق معتمد ثم احجز المقاعد من المختبر، وحدّث قائمة الرحلات في تطبيق السائق. بعد بدء الرحلة سجل الصعود أو عدم الحضور لكل حجز قبل الإنهاء. المختبر ليس تطبيق العملاء الرسمي.
- لا يوجد توصيل من الباب للباب أو إحداثيات المحطات أو تسعير المقاطع أو عروض حقيقية في هذه المرحلة.

## الاختبارات
```bash
npm test
python3 -m unittest discover -s server -p 'test_*.py'
python3 test/browser_test.py
python3 test/connected_browser_test.py
```
اختبارات المتصفح تحتاج Playwright وChromium وPillow. نجحت 12 حالة Node و28 حالة Python (منها 13 حالة جديدة) ومسارا اختبار الواجهات. اختبرنا التنافس المتزامن على المقاعد من حسابين، ودورة الحجز والصعود والإكمال من ثلاث واجهات بموصل داخل العملية. تم فحص HTTP محلياً (GET وطلب OTP ورفض دخول الإدارة). حظر المتصفح في بيئة التنفيذ التنقل إلى localhost؛ لذلك اختبرنا تكامل واجهات السائق والإدارة ومختبر العملاء بموصل اختبار داخل العملية يصل إلى منطق SQLite نفسه بدلاً من HTTP. لا نعتبر ذلك اختبار متصفح شبكي كاملاً، ولا اختبار جهاز Android. لا توجد بيانات فعلية أو أسرار إنتاجية في الحزمة.

## المرحلة التالية — V0.4
خرائط وتحديد نقاط الالتقاء والتتبع المباشر أثناء الرحلات وفق الموافقات، مع تقليل استهلاك البيانات، وإيقاف التتبع بعد انتهاء الرحلة. لا تتبع في الخلفية حالياً. بعد ذلك الإشعارات والمحادثات والأرباح والعمولات وتطبيق العملاء. قبل التشغيل التجاري: مزود OTP حقيقي، بنية آمنة (TLS، تشفير الوثائق، صلاحيات موظفين، سياسات الخصوصية والحذف وتدقيق الأمان)، والتحقق من تراخيص النقل والتأمين.
