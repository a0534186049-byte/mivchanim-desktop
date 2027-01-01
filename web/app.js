(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const data = {
    category: "", mode: "", range1_from: "", range1_to: "",
    range2_from: "", range2_to: "", rashi_total: "10",
    gapat_total: "5", gapat_count: "5", paper: "a4", printer: ""
  };
  let api = null;
  let generated = false;
  let debounceHandle = null;
  let previewRequest = 0;
  let activePreview = Promise.resolve();
  let creating = false;
  let invalidatedWhileCreating = false;
  let windowControlBusy = false;
  let categoryDropdown;
  let modeDropdown;

  function showDialog(title, message, kind) {
    const dialog = $("app-dialog");
    $("dialog-title").textContent = title || "הודעה";
    $("dialog-message").textContent = message || "";
    const symbols = { error: "!", warning: "!", success: "✓", info: "i" };
    $("dialog-symbol").textContent = symbols[kind || "info"] || "i";
    $("dialog-symbol").className = "dialog-symbol " + (kind || "info");
    if (!dialog.open) dialog.showModal();
  }
  function closeDialog() {
    const dialog = $("app-dialog");
    if (dialog.open) dialog.close();
  }
  function setStatus(text) { $("status-line").textContent = text || ""; }
  function setGenerated(value) {
    generated = Boolean(value);
    $("print-button").disabled = !generated;
    $("save-button").disabled = !generated;
    $("save-word-button").disabled = !generated;
    $("regenerate-button").disabled = !generated;
  }
  function setBusy(button, busy) {
    if (!button) return;
    button.disabled = Boolean(busy);
    button.classList.toggle("busy", Boolean(busy));
  }
  function updateFileInfo(state) {
    state = state || {};
    const count = Number(state.question_count || 0);
    const loaded = Boolean(state.excel_path);
    $("file-count").textContent = loaded ? "נטענו " + count.toLocaleString("he-IL") + " שאלות" : "לא נטען מאגר שאלות";
    $("file-path").textContent = state.excel_path || "בחר קובץ Excel כדי להתחיל";
    document.querySelector(".file-info").classList.toggle("loaded", loaded);
    $("reload-file").disabled = !loaded;
  }
  function renderPages(pages) {
    const root = $("preview-pages");
    root.replaceChildren();
    if (!pages || !pages.length) {
      const empty = document.createElement("div");
      empty.className = "preview-loading";
      empty.textContent = "אין תצוגה מקדימה להצגה.";
      root.append(empty);
      return;
    }
    pages.forEach((source, index) => {
      const image = document.createElement("img");
      image.className = "paper-page";
      image.alt = "תצוגה מקדימה – עמוד " + (index + 1);
      image.src = "data:image/png;base64," + source;
      root.append(image);
    });
  }
  function currentPreviewData() {
    return {
      category: data.category,
      range1_from: data.range1_from, range1_to: data.range1_to,
      range2_from: data.range2_from, range2_to: data.range2_to,
      paper: data.paper
    };
  }
  function refreshPreview() {
    if (!api || creating) return Promise.resolve();
    const request = ++previewRequest;
    const snapshot = currentPreviewData();
    // Never let multiple native PDF preview requests run concurrently.
    activePreview = activePreview.catch(() => {}).then(async () => {
      if (request !== previewRequest || creating) return;
      try {
        const result = await api.update_preview(snapshot);
        if (request !== previewRequest) return;
        if (result && result.ok) renderPages(result.pages);
        else if (result) showDialog(result.title || "תצוגה מקדימה", result.message || "לא ניתן לעדכן את התצוגה.", "error");
      } catch (error) {
        if (request === previewRequest) showDialog("תצוגה מקדימה", String(error), "error");
      }
    });
    return activePreview;
  }
  function invalidateExam() {
    setGenerated(false);
    clearTimeout(debounceHandle);
    ++previewRequest;
    if (creating) { invalidatedWhileCreating = true; return; }
    debounceHandle = setTimeout(refreshPreview, 300);
  }
  function updateCountsVisibility() {
    $("rashi-count-section").hidden = data.mode !== "rashi";
    $("gapat-count-section").hidden = data.mode !== "gapat";
  }
  function makeDropdown(containerId, options, placeholder, initialValue, onChange, compact) {
    const root = $(containerId);
    root.replaceChildren();
    if (compact) root.classList.add("compact");
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "dropdown-trigger";
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    const value = document.createElement("span");
    value.className = "dropdown-value";
    const chevron = document.createElement("i");
    chevron.className = "chevron";
    trigger.append(value, chevron);
    const menu = document.createElement("div");
    menu.className = "dropdown-menu";
    menu.setAttribute("role", "listbox");
    menu.hidden = true;
    root.append(trigger, menu);
    let current = initialValue || "";
    let activeIndex = -1;

    const draw = () => {
      const found = options.find((item) => String(item.value) === String(current));
      value.textContent = found ? found.label : placeholder;
      value.classList.toggle("placeholder", !found);
      menu.replaceChildren();
      if (!options.length) {
        const empty = document.createElement("div");
        empty.className = "dropdown-empty";
        empty.textContent = "אין אפשרויות להצגה";
        menu.append(empty);
        return;
      }
      options.forEach((item, index) => {
        const option = document.createElement("button");
        option.type = "button";
        option.className = "dropdown-option";
        option.textContent = item.label;
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", String(String(item.value) === String(current)));
        option.addEventListener("mouseenter", () => { activeIndex = index; highlight(); });
        option.addEventListener("click", () => {
          current = String(item.value);
          draw();
          close();
          onChange(current);
          trigger.focus();
        });
        menu.append(option);
      });
    };
    const highlight = () => {
      const items = Array.from(menu.querySelectorAll(".dropdown-option"));
      items.forEach((item, index) => item.classList.toggle("keyboard-active", index === activeIndex));
      if (items[activeIndex]) items[activeIndex].scrollIntoView({ block: "nearest" });
    };
    const open = () => {
      document.querySelectorAll(".dropdown.open").forEach((other) => {
        if (other !== root) {
          other.classList.remove("open");
          const otherTrigger = other.querySelector(".dropdown-trigger");
          const otherMenu = other.querySelector(".dropdown-menu");
          if (otherTrigger) otherTrigger.setAttribute("aria-expanded", "false");
          if (otherMenu) otherMenu.hidden = true;
        }
      });
      root.classList.add("open");
      menu.hidden = false;
      trigger.setAttribute("aria-expanded", "true");
      activeIndex = Math.max(0, options.findIndex((item) => String(item.value) === String(current)));
      highlight();
    };
    const close = () => {
      root.classList.remove("open");
      trigger.setAttribute("aria-expanded", "false");
      menu.hidden = true;
      activeIndex = -1;
    };
    trigger.addEventListener("click", () => root.classList.contains("open") ? close() : open());
    trigger.addEventListener("keydown", (event) => {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
        event.preventDefault();
        if (!root.classList.contains("open")) open();
        else {
          if (event.key === "ArrowDown") activeIndex = Math.min(options.length - 1, activeIndex + 1);
          if (event.key === "ArrowUp") activeIndex = Math.max(0, activeIndex - 1);
          if (event.key === "Enter" || event.key === " ") {
            menu.querySelectorAll(".dropdown-option")[activeIndex]?.click();
            return;
          }
          highlight();
        }
      } else if (event.key === "Escape") close();
    });
    document.addEventListener("mousedown", (event) => { if (!root.contains(event.target)) close(); });
    draw();
    return {
      setOptions(next) {
        options = next || [];
        if (!options.some((item) => String(item.value) === String(current))) current = "";
        draw();
      },
      setValue(next) { current = next || ""; draw(); },
      getValue() { return current; }
    };
  }

  function bindInputs() {
    const bindings = [
      ["range1-from", "range1_from"], ["range1-to", "range1_to"],
      ["range2-from", "range2_from"], ["range2-to", "range2_to"],
      ["rashi-total", "rashi_total"], ["gapat-total", "gapat_total"],
      ["gapat-count", "gapat_count"]
    ];
    bindings.forEach(([id, key]) => {
      $(id).addEventListener("input", () => {
        data[key] = $(id).value;
        invalidateExam();
        setStatus("הבחירות השתנו — התצוגה מתעדכנת.");
      });
    });
    document.querySelectorAll("[data-paper]").forEach((button) => {
      button.addEventListener("click", () => {
        const next = button.dataset.paper;
        if (data.paper === next) return;
        data.paper = next;
        document.querySelectorAll("[data-paper]").forEach((item) => {
          const active = item.dataset.paper === next;
          item.classList.toggle("active", active);
          item.setAttribute("aria-pressed", String(active));
        });
        invalidateExam();
        setStatus("הבחירות השתנו — התצוגה מתעדכנת.");
      });
    });
    $("choose-file").addEventListener("click", chooseExcel);
    $("reload-file").addEventListener("click", reloadExcel);
    $("create-button").addEventListener("click", createExam);
    $("regenerate-button").addEventListener("click", createExam);
    $("save-button").addEventListener("click", savePdf);
    $("save-word-button").addEventListener("click", saveWord);
    $("print-button").addEventListener("click", printExam);
    $("dialog-close").addEventListener("click", closeDialog);
    $("dialog-ok").addEventListener("click", closeDialog);
  }

  function updateStateFromExcel(result) {
    if (!result || !result.ok) {
      if (result && !result.cancelled) showDialog(result.title || "שגיאה", result.message || "לא ניתן לטעון את הקובץ.", "error");
      return false;
    }
    const opts = [{ label: "בחר מסכת…", value: "" }].concat((result.categories || []).map((name) => ({ label: name, value: name })));
    categoryDropdown.setOptions(opts);
    const selected = result.selected_category || "";
    categoryDropdown.setValue(selected);
    data.category = selected;
    updateFileInfo(result);
    setStatus(result.status || ("נטענו " + Number(result.question_count || 0) + " שאלות."));
    invalidateExam();
    return true;
  }
  async function chooseExcel() {
    setBusy($("choose-file"), true);
    try {
      const result = await api.choose_excel();
      if (updateStateFromExcel(result)) await refreshPreview();
    } catch (error) { showDialog("שגיאה בטעינת Excel", String(error), "error"); }
    finally { setBusy($("choose-file"), false); }
  }
  async function reloadExcel() {
    setBusy($("reload-file"), true);
    try {
      const result = await api.reload_excel(data.category);
      if (updateStateFromExcel(result)) await refreshPreview();
    } catch (error) { showDialog("שגיאה בטעינת Excel", String(error), "error"); }
    finally { setBusy($("reload-file"), false); }
  }
  async function createExam() {
    if (creating) return;
    creating = true;
    invalidatedWhileCreating = false;
    clearTimeout(debounceHandle);
    ++previewRequest;
    setGenerated(false);
    setBusy($("create-button"), true);
    try {
      await activePreview.catch(() => {});
      const result = await api.generate_exam({ ...data });
      if (!result || !result.ok) {
        setGenerated(false);
        showDialog(result?.title || "לא ניתן ליצור מבחן", result?.message || "אירעה שגיאה ביצירת המבחן.", "error");
        setStatus("יצירת המבחן לא הושלמה.");
        invalidatedWhileCreating = true;
        return;
      }
      if (invalidatedWhileCreating) return;
      renderPages(result.pages);
      setGenerated(true);
      setStatus(result.status || "המבחן נוצר בהצלחה.");
      if (result.warning) showDialog(result.warning.title, result.warning.message, result.warning.kind || "warning");
    } catch (error) {
      setGenerated(false);
      showDialog("לא ניתן ליצור מבחן", String(error), "error");
      setStatus("יצירת המבחן לא הושלמה.");
    } finally {
      creating = false;
      setBusy($("create-button"), false);
      if (invalidatedWhileCreating) {
        setGenerated(false);
        await refreshPreview();
      }
    }
  }
  async function savePdf() {
    if (!generated) return;
    setBusy($("save-button"), true);
    try {
      const result = await api.save_pdf();
      if (result?.ok) {
        setStatus(result.status || "המבחן נשמר בהצלחה.");
        showDialog(result.title, result.message, "success");
      } else if (result && !result.cancelled) showDialog(result.title || "שגיאה בשמירה", result.message || "לא ניתן לשמור את הקובץ.", "error");
    } catch (error) { showDialog("שגיאה בשמירה", String(error), "error"); }
    finally { $("save-button").disabled = !generated; $("save-button").classList.remove("busy"); }
  }
  async function saveWord() {
    if (!generated) return;
    setBusy($("save-word-button"), true);
    try {
      const result = await api.save_word();
      if (result?.ok) {
        setStatus(result.status || "המבחן נשמר בהצלחה.");
        showDialog(result.title, result.message, "success");
      } else if (result && !result.cancelled) showDialog(result.title || "שגיאה בשמירה", result.message || "לא ניתן לשמור את הקובץ.", "error");
    } catch (error) { showDialog("שגיאה בשמירה", String(error), "error"); }
    finally { $("save-word-button").disabled = !generated; $("save-word-button").classList.remove("busy"); }
  }
  async function printExam() {
    if (!generated) return;
    setBusy($("print-button"), true);
    try {
      const result = await api.print_exam(data.printer);
      if (result?.ok) {
        setStatus(result.message || "המבחן נשלח למדפסת.");
        showDialog(result.title, result.message, "success");
      } else showDialog(result?.title || "שגיאה בהדפסה", result?.message || "לא ניתן להדפיס את המבחן.", "error");
    } catch (error) { showDialog("שגיאה בהדפסה", String(error), "error"); }
    finally { $("print-button").disabled = !generated; $("print-button").classList.remove("busy"); }
  }

  function syncWindowButton(result) {
    if (!result?.ok) return;
    const button = $("window-toggle");
    button.textContent = result.maximized ? "❐" : "□";
    button.title = result.maximized ? "שחזר חלון" : "הגדל חלון";
    button.setAttribute("aria-label", button.title);
  }
  function setupWindowControls() {
    const controls = [
      [$("window-close"), "close_window"],
      [$("window-toggle"), "toggle_window"],
      [$("window-minimize"), "minimize_window"]
    ];
    for (const [button, method] of controls) {
      button.disabled = false;
      button.addEventListener("mousedown", event => event.stopPropagation());
      button.addEventListener("click", async event => {
        event.stopPropagation();
        if (!api || windowControlBusy) return;
        windowControlBusy = true;
        controls.forEach(([b]) => { b.disabled = true; });
        try {
          const result = await api[method]();
          if (result?.ok === false) showDialog("פעולת חלון", result.message || "לא ניתן לשנות את מצב החלון.", "error");
          else syncWindowButton(result);
        } catch (error) { showDialog("פעולת חלון", String(error), "error"); }
        finally {
          // Prevent rapid repeated state transitions while Windows is resizing.
          setTimeout(() => {
            windowControlBusy = false;
            controls.forEach(([b]) => { b.disabled = false; });
          }, 180);
        }
      });
    }
    let stateTimer;
    const sync = () => {
      if (windowControlBusy || !api || !api.get_window_state) return;
      api.get_window_state().then(syncWindowButton).catch(() => {});
    };
    window.addEventListener("resize", () => {
      clearTimeout(stateTimer);
      stateTimer = setTimeout(sync, 180);
    });
    sync();
  }

  function initialize(state) {
    updateFileInfo(state);
    const categories = [{ label: "בחר מסכת…", value: "" }].concat((state.categories || []).map((name) => ({ label: name, value: name })));
    const initialCategory = state.selected_category || "";
    categoryDropdown = makeDropdown("category-dropdown", categories, "בחר מסכת…", initialCategory, (value) => {
      data.category = value;
      invalidateExam();
      setStatus("הבחירות השתנו — התצוגה מתעדכנת.");
    }, false);
    modeDropdown = makeDropdown("mode-dropdown", [
      { label: "בחר סוג מבחן…", value: "" },
      { label: "רש״י – גמרא ורש״י", value: "rashi" },
      { label: "גפ״ת – גמרא, רש״י ותוספות", value: "gapat" }
    ], "בחר סוג מבחן…", "", (value) => {
      data.mode = value;
      updateCountsVisibility();
      invalidateExam();
      setStatus("הבחירות השתנו — התצוגה מתעדכנת.");
    }, false);
    const printers = (state.printers || []).map((name) => ({ label: name, value: name }));
    const printerChoices = printers.length ? printers : [{ label: "לא נמצאה מדפסת", value: "" }];
    const defaultPrinter = state.default_printer || "";
    makeDropdown("printer-dropdown", printerChoices, "בחר מדפסת", defaultPrinter, (value) => { data.printer = value; }, true);
    data.printer = defaultPrinter || (printerChoices[0].value || "");
    data.category = initialCategory;
    data.mode = "";
    bindInputs();
    updateCountsVisibility();
    setStatus(state.status || "בחר קובץ Excel כדי להתחיל.");
    if (state.pages) renderPages(state.pages);
    else refreshPreview();
    setGenerated(false);
  }
  let started = false;
  async function start() {
    try {
      if (started || !window.pywebview || !window.pywebview.api) return;
      started = true;
      api = window.pywebview.api;
      setupWindowControls();
      const state = await api.get_initial_state();
      initialize(state || {});
      api.frontend_ready().catch(() => {});
      if (state && state.startup_error) {
        showDialog(
          state.startup_error.title || "שגיאה בטעינת Excel",
          state.startup_error.message || "לא ניתן לטעון את קובץ Excel האחרון.",
          "error"
        );
      }
      if (state && state.excel_path) setStatus(state.status || "מאגר השאלות נטען בהצלחה.");
      if (state && state.prompt_for_excel) setTimeout(chooseExcel, 250);
    } catch (error) { showDialog("שגיאה בהפעלת התוכנה", String(error), "error"); }
  }
  window.addEventListener("pywebviewready", start);
  if (window.pywebview && window.pywebview.api) start();
})();