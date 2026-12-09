(() => {
  "use strict";

  const paperSelect = document.getElementById("paper-size");
  const dynamicPageRule = document.getElementById("dynamic-page-rule");
  const statusMessage = document.getElementById("status-message");
  const printButton = document.getElementById("print-button");
  const pdfButton = document.getElementById("pdf-button");

  function setPaperSize() {
    const paper = paperSelect.value;
    const cssPaper = paper.toUpperCase();

    document.documentElement.dataset.paper = paper;
    document.body.dataset.paper = paper;
    dynamicPageRule.textContent = "@page { size: " + cssPaper + "; margin: 0; }";

    statusMessage.textContent =
      paper === "a4"
        ? "תצוגת A4 נבחרה. בדוק את גודל הדף ואת השוליים."
        : "תצוגת A5 נבחרה. בדוק את גודל הדף ואת השוליים.";
  }

  function openPrintDialog(mode) {
    setPaperSize();

    if (mode === "pdf") {
      statusMessage.textContent =
        "בחלון ההדפסה בחר Save as PDF או Microsoft Print to PDF, ואז בחר היכן לשמור.";
    } else {
      statusMessage.textContent =
        "בחלון ההדפסה בחר את המדפסת הרצויה ובדוק את התצוגה.";
    }

    // Give WebView2 two paint frames to apply the selected @page rule.
    requestAnimationFrame(() => {
      requestAnimationFrame(() => window.print());
    });
  }

  paperSelect.addEventListener("change", setPaperSize);
  printButton.addEventListener("click", () => openPrintDialog("printer"));
  pdfButton.addEventListener("click", () => openPrintDialog("pdf"));

  window.addEventListener("afterprint", () => {
    statusMessage.textContent =
      "חלון ההדפסה נסגר. בדוק את הפלט שנשמר או הודפס.";
  });

  window.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "p") {
      event.preventDefault();
      openPrintDialog("printer");
    }
  });

  setPaperSize();
})();
