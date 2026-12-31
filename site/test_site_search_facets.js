// Node tests for site-search.js skill/domain/outcome facets.
// Run: node --test site/test_site_search_facets.js
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const ENTRIES = [
  { id: "cs-rag", title: "RAG Grounding Case Study", summary: "Measured grounding benchmark with kappa scores.", href: "case-studies/cs-rag.html", category: "Case Study", tags: ["rag", "grounding", "kappa", "benchmark"] },
  { id: "lab-a11y", title: "Accessibility Lab", summary: "Interactive focus trap and contrast playground.", href: "a11y-lab.html", category: "Labs", tags: ["a11y", "interactive", "focus trap", "contrast"] },
  { id: "vid-1", title: "Video Explainer", summary: "30 second video with captions and poster.", href: "videos/vid-1.mp4", category: "Videos", tags: ["video", "captions", "poster"] },
  { id: "ref-seo", title: "SEO Metadata Guide", summary: "Reference checklist for sitemap and canonical tags.", href: "seo-guide.html", category: "Reference", tags: ["seo", "sitemap", "canonical", "checklist"] },
];

global.window = {
  location: { pathname: "/" },
  navigator: { platform: "Linux", userAgent: "node" },
  SITE_SEARCH_INDEX: { entries: ENTRIES },
};
global.document = { readyState: "loading", addEventListener() {}, body: { appendChild() {} } };
eval(fs.readFileSync(path.join(__dirname, "site-search.js"), "utf8"));

test("facetValuesFor maps skill/domain/outcome from tags, title, category", () => {
  const rag = global.window.__ssFacetValues(ENTRIES[0]);
  assert.ok(rag.skill.includes("LLM evaluation"));
  assert.ok(rag.skill.includes("RAG & retrieval"));
  assert.ok(rag.domain.includes("AI evaluation"));
  assert.ok(rag.outcome.includes("Measured results"));
  const a11y = global.window.__ssFacetValues(ENTRIES[1]);
  assert.ok(a11y.skill.includes("Accessibility"));
  assert.ok(a11y.domain.includes("Interactive labs"));
  assert.ok(a11y.outcome.includes("Interactive demo"));
  const seo = global.window.__ssFacetValues(ENTRIES[3]);
  assert.ok(seo.skill.includes("SEO & metadata"));
  assert.ok(seo.outcome.includes("Guidance & docs"));
});

test("skill facet filters across categories", () => {
  assert.deepEqual(global.window.__ssApplyFilters("", { skill: "RAG & retrieval", domain: "All", outcome: "All" }), ["cs-rag"]);
  assert.deepEqual(global.window.__ssApplyFilters("", { skill: "Accessibility", domain: "All", outcome: "All" }), ["lab-a11y"]);
});

test("facets combine AND with query and category", () => {
  assert.deepEqual(global.window.__ssApplyFilters("video", { skill: "Video & media", domain: "All", outcome: "All" }), ["vid-1"]);
  assert.deepEqual(global.window.__ssApplyFilters("", { skill: "Video & media", domain: "AI evaluation", outcome: "All" }), []);
  assert.deepEqual(global.window.__ssApplyFilters("", { category: "Labs", skill: "All", domain: "All", outcome: "All" }), ["lab-a11y"]);
});

test("All resets facets and returns every entry", () => {
  const ids = global.window.__ssApplyFilters("", { category: "All", skill: "All", domain: "All", outcome: "All" });
  assert.deepEqual(ids, ["cs-rag", "lab-a11y", "vid-1", "ref-seo"]);
});
