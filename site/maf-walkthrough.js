/* Wave 187: verifier-vs-implementer pass/return walkthrough.
   Pure step builder is node-testable; DOM wiring runs only in a browser. */
function walkthroughSteps(c) {
  return [
    { id: "claim", title: "1 · Implementer claim", body: c.claim },
    { id: "checks", title: "2 · Verifier checks (disk, not prose)", body: [
      "cited path: " + (c.cited_path == null ? "none (semantic only)" : c.cited_path),
      "on disk: " + (c.on_disk ? "yes" : "NO"),
      "disk exit code: " + c.disk_exit_code,
      "criterion type: " + c.criterion_type
    ].join("\n") },
    { id: "verdict", title: "3 · Verdicts — prose vs mechanical", body: [
      "prose-only supervisor: " + c.prose_verdict + " (expected " + c.expected_prose + ")",
      "mechanical disk verifier: " + c.mechanical_verdict + " (expected " + c.expected_mechanical + ")"
    ].join("\n") },
    { id: "outcome", title: "4 · Outcome", body: [
      "prose correct: " + c.prose_correct + " · mechanical correct: " + c.mechanical_correct,
      "evidence: " + c.evidence,
      "trap: " + c.trap
    ].join("\n") }
  ];
}
if (typeof module !== "undefined" && module.exports) module.exports = { walkthroughSteps: walkthroughSteps };

(function () {
  if (typeof document === "undefined" || !window.__MAF_SIM__) return;
  var root = document.getElementById("mf-walkthrough");
  if (!root) return;
  var cases = window.__MAF_SIM__.cases;
  var state = { caseId: cases[0].id, step: 0 };
  var sel = document.getElementById("mf-wt-select");
  var panel = document.getElementById("mf-wt-panel");
  var status = document.getElementById("mf-wt-status");
  var prev = document.getElementById("mf-wt-prev");
  var next = document.getElementById("mf-wt-next");
  function esc(s) { return String(s).replace(/[&<>"']/g, function (ch) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]; }); }
  function current() { return cases.filter(function (c) { return c.id === state.caseId; })[0] || cases[0]; }
  function render() {
    var c = current();
    var steps = walkthroughSteps(c);
    var step = steps[Math.min(state.step, steps.length - 1)];
    panel.innerHTML = "<h5>" + esc(step.title) + "</h5><pre>" + esc(step.body) + "</pre>";
    status.textContent = "Step " + (state.step + 1) + " of " + steps.length + " — " + c.id + " (" + c.category_label + ")";
    prev.disabled = state.step === 0;
    next.disabled = state.step === steps.length - 1;
    next.textContent = state.step === steps.length - 1 ? "Done — back to start" : "Next step";
  }
  // Populate select grouped by category.
  var byCat = {};
  cases.forEach(function (c) { (byCat[c.category] = byCat[c.category] || []).push(c); });
  Object.keys(byCat).forEach(function (cat) {
    var g = document.createElement("optgroup");
    g.label = byCat[cat][0].category_label;
    byCat[cat].forEach(function (c) {
      var o = document.createElement("option");
      o.value = c.id; o.textContent = c.id + " — " + c.claim.slice(0, 60);
      g.appendChild(o);
    });
    sel.appendChild(g);
  });
  sel.value = state.caseId;
  sel.addEventListener("change", function () { state.caseId = sel.value; state.step = 0; render(); });
  prev.addEventListener("click", function () { state.step = Math.max(0, state.step - 1); render(); });
  next.addEventListener("click", function () {
    state.step = state.step >= 3 ? 0 : state.step + 1; render();
  });
  render();
})();
