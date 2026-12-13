# מערכת מבחנים

תוכנת Windows בעברית ליצירת מבחני גמרא מתוך קובץ Excel מקומי.

## מה כלול
- בחירת מאגר Excel ושמירת הנתיב האחרון.
- יצירת מבחני רש״י וגפ״ת עם טווחי דפים.
- שמירת סדר השאלות לפי הדפים וסדר השורות המקורי בתוך כל דף.
- שמירת סדר התשובות בדיוק לפי עמודות Excel.
- תצוגה מקדימה, שמירת PDF והדפסה.
- ממשק עברי RTL בעיצוב טורקיז עם תיבות וכפתורים מעוגלים.
- גופן David Libre מוטמע מקומית.

## הפעלה למפתח
דרישות לבנייה: Windows 10 ומעלה ו־Python 3.13. ממשק הגרסה הנוכחית מבוסס Tkinter, ותצוגת ה־PDF נעשית באמצעות PDFium. אין שימוש ב־Electron, ב־Node.js או ב־WebView2 בקוד הענף הזה.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
python build/prepare_assets.py
.\.venv\Scripts\python.exe app.py
~~~

## בניית מתקין Windows
GitHub Actions בונה את Mivchanim-Setup.exe באמצעות PyInstaller ו־Inno Setup. המשתמש הסופי אינו צריך להתקין Python או Node.js. הגופן ורכיבי התוכנה נארזים במתקין, ולכן התוכנה אינה צריכה חיבור רשת בזמן הפעלה.

## קובץ Excel
הקובץ נקרא בלבד. המערכת משתמשת בעמודות A–I: קטגוריה, גרש״י/גפ״ת, דף, שאלה, תשובה 1–4 ותשובה נכונה (מידע בלבד).

## בדיקות
~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~
