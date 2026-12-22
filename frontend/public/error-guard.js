// Swallows a DataCloneError some browsers raise when a PerformanceServerTiming
// entry is posted between frames; it is noise, not an application error.
// Loaded as a file because the Content-Security-Policy allows no inline script.
window.addEventListener("error", function (e) {
  if (e.error instanceof DOMException && e.error.name === "DataCloneError" &&
      e.message && e.message.includes("PerformanceServerTiming")) {
    e.stopImmediatePropagation();
    e.preventDefault();
  }
}, true);
