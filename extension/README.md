# إضافة سحاب للمتصفح · Sahab browser extension

<div dir="rtl">

## ما الذي تفعله؟

تضيف هذه الإضافة أمر **«تنزيل بسحاب»** إلى القائمة التي تظهر عند النقر بزر الفأرة الأيمن على أي صفحة أو رابط أو مقطع مرئي أو صوتي، وزرًّا في شريط أدوات المتصفح. عند اختيار الأمر تُرسَل الوصلة إلى برنامج سحاب المثبّت على جهازك، فيفتح نافذته ويعرض التنزيل لتؤكده.

ترتيب اختيار الرابط: رابط العنصر الذي نقرت عليه، ثم مصدر المقطع المرئي أو الصوتي إن كان رابطًا عاديًّا (<bdi>http/https</bdi>)، ثم عنوان الصفحة نفسها.

## التثبيت (مرة واحدة)

تأتي الإضافة في مجلد اسمه <bdi>extension</bdi> بجوار <bdi>Sahab.exe</bdi> (في مجلد التثبيت، أو داخل مجلد النسخة المحمولة). يمكنك فتحه من سحاب: الإعدادات ← «إضافة المتصفح» ← «فتح مجلد الإضافة».

**<bdi>Google Chrome</bdi> أو <bdi>Microsoft Edge</bdi>:**

1. افتح صفحة الإضافات: <bdi>chrome://extensions</bdi> في كروم، أو <bdi>edge://extensions</bdi> في إيدج.
2. فعّل **«وضع المطوّر» (<bdi>Developer mode</bdi>)**.
3. اضغط **«تحميل غير محزّم» (<bdi>Load unpacked</bdi>)** واختر مجلد <bdi>extension</bdi> المجاور لـ <bdi>Sahab.exe</bdi>.
4. (اختياري) ثبّت أيقونة سحاب في شريط الأدوات من زر الإضافات.

لا تحذف المجلد ولا تنقله بعد التثبيت؛ فالمتصفح يقرأ الإضافة منه مباشرة.

**<bdi>Firefox</bdi> (تجريبي):** افتح <bdi>about:debugging</bdi> ← «هذا الـ <bdi>Firefox</bdi>» ← «تحميل إضافة مؤقتة» واختر ملف <bdi>manifest.json</bdi>. تُزال الإضافة المؤقتة عند إغلاق المتصفح.

## سؤال «فتح سحاب؟»

في أول استخدام يسألك المتصفح: هل تريد فتح <bdi>Sahab</bdi>؟ فعّل خيار «السماح دائمًا» ثم اضغط «فتح»، ولن يتكرر السؤال. يحتاج ذلك إلى أن يكون سحاب مثبّتًا بالمثبِّت، أو أن تكون النسخة المحمولة قد شُغّلت مرة واحدة على الأقل حتى تُسجّل بروتوكول <bdi>sahab://</bdi>.

## الخصوصية

- لا تتصل الإضافة بأي خادم، ولا تحتوي على شيفرة تُجلب من الإنترنت، ولا تحفظ أي بيانات.
- كل ما تفعله أنها تمرّر الرابط الذي اخترته إلى برنامج سحاب على **هذا الجهاز** فقط.
- الأذونات المطلوبة: <bdi>contextMenus</bdi> (أمر القائمة) و<bdi>activeTab</bdi> (قراءة عنوان التبويب الحالي لحظة نقرك فقط).

</div>

---

## What it does

Adds **"Download with Sahab"** to the right-click menu on pages, links, videos and audio, plus a toolbar button. Choosing it hands the link to the Sahab app installed on this PC, which opens and shows the download for you to confirm.

URL choice: the clicked link, then the video/audio source if it is a plain http(s) URL (never `blob:`/`data:`), then the page address.

## Install (one time)

The extension ships in a folder named `extension` next to `Sahab.exe` (in the install folder, or inside the portable folder). Sahab can open it for you: Settings → "Browser extension" → "Open extension folder".

**Chrome / Edge:**

1. Open `chrome://extensions` (Chrome) or `edge://extensions` (Edge).
2. Turn on **Developer mode**.
3. Click **Load unpacked** and pick the `extension` folder next to `Sahab.exe`.
4. Optionally pin the Sahab icon to the toolbar.

Do not delete or move that folder afterwards — the browser loads the extension from it.

**Firefox (experimental):** `about:debugging` → "This Firefox" → "Load Temporary Add-on…" and pick `manifest.json`. Temporary add-ons are removed when Firefox closes.

## The "Open Sahab?" prompt

The first time, the browser asks whether to open Sahab. Tick "Always allow" and click Open; it won't ask again. This needs Sahab installed with the setup, or the portable `Sahab.exe` run at least once so it registers the `sahab://` protocol.

## Privacy

- No servers, no remote code, no storage.
- It only passes the link you chose to the Sahab app on **this PC**.
- Permissions: `contextMenus` (the menu item) and `activeTab` (reads the current tab's address only at the moment you click).
