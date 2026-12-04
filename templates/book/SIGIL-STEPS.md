# خطوات Sigil (تنفّذها بيدك، ولقطة شاشة بعد كل خطوة)

قبل البدء: شغّل `python -X utf8 <skill>/scripts/build_book_pages.py --project .` حتى يكتب `book/sigil-inbox/` (الصفحات المصمَّمة وملفاتها) وينتهي بـ `OK`.
افتح Sigil على ناتج calibre: `powershell -File <skill>\scripts\apps.ps1 -App sigil -File book\calibre\<الملف>.epub`

1. **افتح الكتاب** وتأكد أن شريط العنوان يُظهر `epub3`. 📸
2. **أعد تسمية الصفحات** بترتيبها (كليك يمين على الملف ← **Rename**، أو Ctrl+Alt+R): `01-cover.xhtml` ثم `02-assignment.xhtml` … حتى `13-references.xhtml`، كما في `book/sigil-inbox/Text/`. Sigil يحدّث الروابط بينها. إن كان أول ملف `titlepage.xhtml` (صورة الغلاف) فاتركه باسمه. 📸
3. **Tools ← Restructure Epub to Sigil Norm** (المجلدات: Text و Styles و Images و Audio و Fonts و Misc). 📸
4. **Add Existing Files** (كليك يمين في Book Browser): أضف كل ما في `book/sigil-inbox/` ما عدا مجلد `Text`: `Styles/book.css` و `Misc/book.js` والصور والصوت والخطوط. Sigil يضع كل ملف في مجلده. 📸
   - ⚠️ **لا تستبدل ملف صوت موجوداً بالإضافة فوقه**: Sigil 2.8.6 يُغلق فجأة. احذف القديم أولاً (كليك يمين ← Delete)، ثم أضف الجديد بالاسم نفسه، ثم احفظ فوراً.
5. **الصق كل صفحة**: افتح الصفحة في Book Browser (حدّد سطرها ثم Enter، وتأكد من اسم التبويب المفتوح)، ثم في **Code View**: Ctrl+A ثم الصق محتوى الملف المقابل من `book/sigil-inbox/Text/` (افتحه في المفكرة وانسخ الكل). كرّر للصفحات الثلاث عشرة. 📸 (لقطة لكل صفحة أو لأهمها)
   - كل صفحة ملصوقة تحمل على عنوانها `id="id_<الاسم>"` نفسه الذي صنعه calibre من الإشارة المرجعية في Word، فلا تنكسر الروابط.
6. **احذف** ملفات CSS القديمة التي جاءت من calibre (`stylesheet.css` و `page_styles.css`) إن لم تعد صفحة تستعملها، والصور التي لم تعد مستعملة (لا تستعمل Delete Unused Media Files على الصوت: لا يرى `<source>`). 📸
7. **Tools ← Epub3 Tools ← Update Manifest Properties** (يضبط `scripted` و `svg` و `nav`). 📸
8. **Tools ← Table Of Contents ← Generate Table Of Contents**: تظهر عناوين h1 فقط (العناوين الأصغر عليها `sigil_not_in_toc`). بعد التوليد افتح `nav.xhtml` وأضف `dir="rtl"` على وسم `<html>` إن لم يكن موجوداً. 📸
9. **Metadata Editor** (F8): العنوان، المؤلف، اللغة `ar`. 📸
10. **F7** (Well-Formed Check): المطلوب لا أخطاء. 📸
11. **Save** (Ctrl+S). هذا الملف هو كتابك النهائي، ولا يُشغَّل عليه أي شيء بعد Sigil. 📸
12. انسخ الملف إلى `book/out/book.epub` وافحص النسخة:
    `python -X utf8 <skill>/scripts/inspect_epub.py book/out/book.epub --final --strict`
    ثم `powershell -File <skill>\scripts\epubcheck.ps1 -Epub book\out\book.epub` (المطلوب 0 أخطاء). 📸
13. افتح **نسخة** في العارض: `apps.ps1 -App viewer -File book\out\book.epub`، وجرّب كل رابط وكل صفحة بعرض نافذتين مختلفتين. 📸

إن وجدت خطأ بعد الحفظ: صحّحه داخل Sigil (الصق الملف المعدَّل في Code View، ثم F7، ثم Save)، ثم أعد النسخ والفحص.
