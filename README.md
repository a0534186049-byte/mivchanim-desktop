# מערכת מבחנים

תוכנת Windows בעברית ליצירת מבחני גמרא מתוך מאגר שאלות Excel מקומי.

## מה מקבלים

- קובץ התקנה יחיד: `Mivchanim-Setup.exe`.
- התקנה והפעלה מלאה ללא חיבור לאינטרנט, גם בהפעלה הראשונה.
- אין צורך להתקין Python, Node.js, WebView2, דפדפן או רכיב נוסף.
- גופני Frank Ruhl Libre כלולים בקובצי התוכנה ומוטמעים ב־PDF.
- תצוגה מקדימה נבנית מאותו PDF שמודפס ונשמר, כדי לשמור על התאמה.
- יצירת PDF והדפסה באמצעות רכיבים הכלולים בתוכנה וב־Windows.
- קיצור דרך בשולחן העבודה ובתפריט התחלה, והסרה מסודרת דרך Windows.

התוכנה מיועדת ל־Windows 10 ומעלה, 64-bit.

## הפעלה ראשונה

1. פותחים את `Mivchanim-Setup.exe` ומבצעים התקנה רגילה.
2. מפעילים את "מערכת מבחנים" מקיצור הדרך.
3. בבחירה הראשונה מצביעים על קובץ מאגר השאלות `.xlsx`.
4. בהפעלות הבאות התוכנה טוענת אוטומטית את הקובץ האחרון שנבחר, כל עוד הוא עדיין קיים.

קובץ Excel נשאר במחשב המקומי ונקרא לקריאה בלבד. התוכנה אינה משנה אותו ואינה שולחת נתונים החוצה. הנתיב האחרון נשמר ב־`%APPDATA%\מערכת מבחנים\settings.json`.

## לוגיקת יצירת המבחן

- **רש״י:** הגרלה של עד הכמות שנבחרה לכל דף, מתוך שאלות רש״י של אותו דף.
- **גפ״ת:** בחירת כמות כוללת למבחן ומתוכה כמות שאלות גפ״ת; יתר השאלות הן רש״י, כמו באב־הטיפוס.
- שתי קבוצות טווחי דפים אפשריות. חפיפה בין הטווחים אינה גורמת לכפילות.
- השאלות מסודרות לפי מספר הדף, ובתוך אותו דף נשמר הסדר המקורי שלהן בקובץ Excel.
- התשובות מוצגות בסדר המקורי שלהן, ללא ערבוב.
- מספור השאלות בגימטריה, כולל ט״ו, ט״ז ומספרים גדולים יותר.
- בראש דף המבחן מופיע בס״ד.

## הדפסה ו־PDF

התוכנה יוצרת את המבחן כ־PDF פנימי, מציגה תצוגה מקדימה מתוך אותו מסמך, ושומרת את ה־PDF ישירות לפי בחירת המשתמש. פעולת ההדפסה שולחת את עמודי ה־PDF למדפסת Windows שנבחרה דרך מנהל ההדפסה של Windows. אין צורך בדפדפן או בקורא PDF חיצוני.

## מבנה קוד המקור

קובצי הפרויקט והבדיקות נמצאים ב־`source-bundle.zip`. לאחר הורדת המאגר יש לפרוס אותם לתיקיית העבודה באמצעות PowerShell:

```powershell
Expand-Archive -LiteralPath .\source-bundle.zip -DestinationPath . -Force
```

תהליכי GitHub Actions פורסים את קובצי המקור אוטומטית לפני הבדיקות והבנייה.

## בנייה למפתחים

נדרשים Windows 10/11 64-bit ו־Python 3.13 בסביבת הפיתוח בלבד.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
python build\prepare_assets.py
python -m unittest discover -s tests -v
python -m PyInstaller --noconfirm --clean --windowed --onedir --name Mivchanim --icon assets\mivchanim.ico --add-data "assets;assets" --collect-all pypdfium2 --collect-all reportlab --collect-all openpyxl --collect-all PIL --hidden-import win32timezone --hidden-import win32print --hidden-import win32gui --hidden-import win32ui app.py
```

לאחר מכן מתקינים את Inno Setup ומריצים:

```powershell
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" build\installer.iss
```

קובץ ההתקנה ייווצר בתיקייה `dist\installer`.

## בדיקות

בדיקות אוטומטיות מכסות קריאת Excel, מיפוי סוגי השאלות, הגרלה, סדר השאלות, טווחים, גימטריה ויצירת PDF. בדיקת ההתקנה וההדפסה בפועל נדרשת על מחשב Windows נקי ומדפסת זמינה.

## גופן

הגופן Frank Ruhl Libre מופץ עם התוכנה בהתאם לרישיון SIL Open Font License 1.1. עותק הרישיון מצורף בתיקיית `assets`.
