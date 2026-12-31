# מערכת מבחנים

תוכנת Windows בעברית ליצירת מבחני גמרא מתוך קובץ Excel מקומי.

## מה כלול
- בחירת מאגר Excel ושמירת הנתיב האחרון.
- יצירת מבחני רש״י וגפ״ת עם טווחי דפים.
- שמירת סדר השאלות לפי הדפים וסדר השורות המקורי בתוך כל דף.
- שמירת סדר התשובות בדיוק לפי עמודות Excel.
- תצוגה מקדימה, שמירת PDF, שמירת Word הניתן לעריכה והדפסה.
- ממשק עברי RTL בעיצוב טורקיז עם תיבות וכפתורים מעוגלים.
- גופן David Libre מוטמע מקומית.

## הפעלה למפתח
דרישות לבנייה: Windows 10 ומעלה ו־Python 3.13. ממשק הגרסה הנוכחית מבוסס pywebview עם Microsoft Edge WebView2 Runtime, ותצוגת ה־PDF נעשית באמצעות PDFium. אין שימוש ב־Electron או ב־Node.js.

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


## עדכון גרסה קיימת
- כדי לעדכן, מורידים ומפעילים את `Mivchanim-Setup.exe` החדש. אין להסיר קודם את הגרסה הקיימת.
- המתקין שומר על אותו `AppId`, מזהה את תיקיית ההתקנה הקודמת ומשתמש בה. בעדכון רגיל מסך בחירת תיקיית ההתקנה מוסתר, כדי למנוע התקנה נפרדת בטעות.
- קובצי התוכנה מוחלפים בתיקיית ההתקנה; קובץ הנתונים של ההגדרות נשאר בתיקיית המשתמש של Windows: `%APPDATA%\מערכת מבחנים\settings.json`. קובץ ה־Excel המקורי נשאר במקומו.
- חובה להשאיר את ערך `AppId` קבוע בכל גרסה עתידית. שינוי שלו יגרום למתקין להתייחס לגרסה כאל יישום נפרד.
- מספר הגרסה של המתקין נבנה אוטומטית מתוך מספר הריצה של GitHub Actions.

## Design A

The Windows app uses the bundled Hebrew WebView interface in `web/`. The original app logic remains in `exam_logic.py`, `excel_loader.py`, and `pdf_builder.py`.
