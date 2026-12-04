# خطوات calibre (تنفّذها بيدك، ولقطة شاشة بعد كل خطوة)

قبل البدء: افتح ملف `book/word/book.generated.docx` في Word، وتأكد من العناوين (View ← Navigation Pane: ثلاث عشرة صفحة)، ثم احفظه من Word باسم `book/word/book.docx`. هذا الملف هو الذي يدخل calibre.
افتح calibre: `powershell -File <skill>\scripts\apps.ps1 -App calibre` (أضف `-Profile <مجلد>` إن أردت ألا تمسّ إعداداتك ومكتبتك).

1. **Add books** (أو اسحب الملف إلى النافذة): أضف `book/word/book.docx`. 📸
2. اختر الكتاب ثم **Edit metadata**:
   - **Title**: عنوان الكتاب كما في `identity.book_title`.
   - **Author(s)**: اسمك.
   - **Languages**: اكتب `Arabic` واخترها من القائمة.
   - **Cover** (اختياري): صورة الغلاف إن كانت عندك.
   ثم **OK**. 📸
3. **Convert books** ← في الأعلى يمين: **Output format: EPUB**. 📸
4. **Look & feel** ← تبويب **Styling** ← **Filter style information**: ضع علامة على **Fonts** و **Colors**. 📸
5. **DOCX input** ← ضع علامة على **Do not try to autodetect a cover from images in the document**. 📸
6. **EPUB output** ← **EPUB version: 3** (الافتراضي 2، فلا تنسَها). 📸
7. **OK**، وانتظر حتى يصير **Jobs: 0** أسفل يمين النافذة. 📸
8. اختر الكتاب ← سهم **Save to disk** ← **Save only EPUB format to disk in a single folder** ← اختر المجلد `book/calibre/`. 📸
9. افحص الناتج (قراءة فقط، لا يغيّر الملف):
   `python -X utf8 <skill>/scripts/inspect_epub.py book/calibre/<اسم الملف>.epub`
   المطلوب: `package version 3.0` و `dc:language is Arabic` وصفحات `lang` فيها عربية. أسطر `info` عن البقايا وعلامات `[[...]]` متوقعة في هذه المرحلة. 📸

تنبيهات:
- لا تفتح الكتاب في عارض calibre بالنقر المزدوج: العارض يكتب داخل الملف الذي يفتحه. افتح دائماً نسخة: `apps.ps1 -App viewer -File <الملف>` (ينسخه إلى `book/out/_view/` أولاً).
- إن خرجت الصفحات `lang="en"`: ملف Word لم يُبنَ من السكربت أو تغيّرت لغته. أعد بناءه بـ `build_book_docx.py` وافحصه بـ `build_book_docx.py check`.
