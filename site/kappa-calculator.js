/* ===========================================================================
   kappa-calculator.js — Deterministic Cohen's kappa calculator & paradox lab.
   Schema: l3-portfolio/kappa-calculator/v1
   100% client-side, zero dependencies, zero network fetches.
   UMD export: module.exports under Node (for pytest pins), window.KappaCalc
   in the browser.
   =========================================================================== */
(function (global) {
  'use strict';

  var SCHEMA = 'l3-portfolio/kappa-calculator/v1';
  var DEFAULT_SEED = 42;
  var DEFAULT_BOOTSTRAPS = 2000;
  var EPS = 1e-12;

  function makePresetRows(labels, matrix) {
    var lines = ['rater_a,rater_b'];
    for (var i = 0; i < labels.length; i++) {
      for (var j = 0; j < labels.length; j++) {
        var count = matrix[i][j];
        for (var k = 0; k < count; k++) {
          lines.push(labels[i] + ',' + labels[j]);
        }
      }
    }
    return lines.join('\n');
  }

  var PRESETS = {
    degenerate: {
      id: 'degenerate',
      name: 'Degenerate always-yes judge (CS 07)',
      subtitle: 'yes/yes=36, no/no=0 -> p_o=1.000, p_e=1.000, κ=0.000',
      labels: ['yes', 'no'],
      matrix: [[36, 0], [0, 0]],
      csv: makePresetRows(['yes', 'no'], [[36, 0], [0, 0]])
    },
    balanced: {
      id: 'balanced',
      name: 'Balanced judge pair',
      subtitle: 'N=50 pass/fail -> p_o=0.880, p_e=0.502, κ=0.759',
      labels: ['pass', 'fail'],
      matrix: [[24, 4], [2, 20]],
      csv: makePresetRows(['pass', 'fail'], [[24, 4], [2, 20]])
    },
    prevalence: {
      id: 'prevalence',
      name: 'High-agreement prevalence paradox',
      subtitle: 'N=50 safe/unsafe -> p_o=0.920, p_e=0.887, κ=0.291',
      labels: ['safe', 'unsafe'],
      matrix: [[45, 2], [2, 1]],
      csv: makePresetRows(['safe', 'unsafe'], [[45, 2], [2, 1]])
    }
  };

  /* Deterministic 32-bit PRNG (Mulberry32) */
  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function makeError(code, message) {
    var e = new Error(message);
    e.code = code;
    return e;
  }

  function splitCsvLine(line) {
    var fields = [];
    var cur = '';
    var inQuotes = false;
    for (var i = 0; i < line.length; i++) {
      var ch = line.charAt(i);
      if (ch === '"') {
        if (inQuotes && line.charAt(i + 1) === '"') {
          cur += '"';
          i++;
        } else {
          inQuotes = !inQuotes;
        }
      } else if (ch === ',' && !inQuotes) {
        fields.push(cur.trim());
        cur = '';
      } else {
        cur += ch;
      }
    }
    if (inQuotes) {
      throw makeError('PARSE_ERROR', 'Unclosed quote in CSV line: ' + line);
    }
    fields.push(cur.trim());
    return fields;
  }

  function parseLine(line) {
    var trimmed = line.trim();
    if (!trimmed) return null;
    if (trimmed.indexOf(',') !== -1) {
      return splitCsvLine(trimmed);
    }
    if (trimmed.indexOf('\t') !== -1) {
      return trimmed.split('\t').map(function (s) { return s.trim(); });
    }
    return trimmed.split(/\s+/);
  }

  function isLikelyHeader(pair) {
    var headerWords = {
      rater_a: true, rater_b: true, ratera: true, raterb: true,
      rater1: true, rater2: true, rater_1: true, rater_2: true,
      human: true, judge: true, model: true,
      label_a: true, label_b: true, label1: true, label2: true,
      pred: true, gold: true, actual: true, predicted: true,
      run1: true, run2: true, run_1: true, run_2: true,
      annotator_a: true, annotator_b: true, annotator1: true, annotator2: true
    };
    var p0 = pair[0].toLowerCase();
    var p1 = pair[1].toLowerCase();
    return Boolean(headerWords[p0] && headerWords[p1]);
  }

  function parseLabelColumns(text, options) {
    var opts = options || {};
    var skipHeader = opts.skipHeader === 'always'
      ? 'always'
      : (opts.skipHeader === false || opts.skipHeader === 'never' ? 'never' : 'auto');

    if (typeof text !== 'string') {
      throw makeError('INVALID_INPUT', 'Label input must be a string.');
    }

    var rawLines = text.replace(/\r\n?/g, '\n').split('\n');
    var pairs = [];
    var headerSkipped = false;

    for (var i = 0; i < rawLines.length; i++) {
      var parsed = parseLine(rawLines[i]);
      if (!parsed) continue;
      if (parsed.length < 2) {
        throw makeError('PARSE_ERROR', 'Line ' + (i + 1) + ' has fewer than 2 columns: "' + rawLines[i].trim() + '"');
      }
      if (parsed.length > 2) {
        throw makeError('PARSE_ERROR', 'Line ' + (i + 1) + ' has more than 2 columns (' + parsed.length + ' found). Paste exactly two label columns.');
      }
      if (parsed[0] === '' || parsed[1] === '') {
        throw makeError('PARSE_ERROR', 'Line ' + (i + 1) + ' contains an empty label.');
      }
      if (pairs.length === 0 && !headerSkipped) {
        if (skipHeader === 'always' || (skipHeader === 'auto' && isLikelyHeader(parsed))) {
          headerSkipped = true;
          continue;
        }
      }
      pairs.push([parsed[0], parsed[1]]);
    }

    if (pairs.length === 0) {
      throw makeError('INVALID_INPUT', 'No label pairs found. Paste at least 1 row with two columns.');
    }

    var labelSet = {};
    var labels = [];
    for (var j = 0; j < pairs.length; j++) {
      for (var c = 0; c < 2; c++) {
        var lbl = pairs[j][c];
        if (!Object.prototype.hasOwnProperty.call(labelSet, lbl)) {
          labelSet[lbl] = labels.length;
          labels.push(lbl);
        }
      }
    }

    /* Ensure at least a 2x2 matrix when only one label is present (e.g., all "yes") */
    if (labels.length === 1) {
      var fallbackLabel = labels[0].toLowerCase() === 'yes' ? 'no' : 'other';
      labelSet[fallbackLabel] = 1;
      labels.push(fallbackLabel);
    }

    var k = labels.length;
    var matrix = [];
    for (var r = 0; r < k; r++) {
      var row = [];
      for (var col = 0; col < k; col++) row.push(0);
      matrix.push(row);
    }
    for (var p = 0; p < pairs.length; p++) {
      matrix[labelSet[pairs[p][0]]][labelSet[pairs[p][1]]]++;
    }

    return {
      labels: labels,
      matrix: matrix,
      pairs: pairs,
      headerSkipped: headerSkipped
    };
  }

  function validateMatrix(matrix, labels) {
    if (!Array.isArray(matrix) || matrix.length < 2) {
      throw makeError('INVALID_INPUT', 'Confusion matrix must be at least 2x2.');
    }
    var k = matrix.length;
    var total = 0;
    for (var i = 0; i < k; i++) {
      if (!Array.isArray(matrix[i]) || matrix[i].length !== k) {
        throw makeError('INVALID_INPUT', 'Confusion matrix must be square (' + k + 'x' + k + ').');
      }
      for (var j = 0; j < k; j++) {
        var v = matrix[i][j];
        if (typeof v !== 'number' || !isFinite(v) || v < 0 || Math.floor(v) !== v) {
          throw makeError('INVALID_INPUT', 'Matrix cell [' + i + ',' + j + '] must be a non-negative integer.');
        }
        total += v;
      }
    }
    if (total <= 0) {
      throw makeError('INVALID_INPUT', 'Total observations N must be greater than 0.');
    }
    var outLabels;
    if (Array.isArray(labels) && labels.length === k) {
      outLabels = labels.map(function (s, idx) {
        var t = String(s || '').trim();
        return t || ('class_' + (idx + 1));
      });
    } else {
      outLabels = [];
      for (var m = 0; m < k; m++) outLabels.push(m === 0 ? 'yes' : (m === 1 ? 'no' : 'class_' + (m + 1)));
    }
    return { matrix: matrix, labels: outLabels, n: total, k: k };
  }

  function computeKappaFromMatrix(matrix) {
    var k = matrix.length;
    var n = 0;
    var diag = 0;
    var rowSums = [];
    var colSums = [];
    for (var i = 0; i < k; i++) {
      rowSums.push(0);
      colSums.push(0);
    }
    for (var r = 0; r < k; r++) {
      for (var c = 0; c < k; c++) {
        var v = matrix[r][c];
        n += v;
        rowSums[r] += v;
        colSums[c] += v;
        if (r === c) diag += v;
      }
    }
    var po = diag / n;
    var pe = 0;
    for (var d = 0; d < k; d++) {
      pe += (rowSums[d] / n) * (colSums[d] / n);
    }
    var denom = 1 - pe;
    var degenerate = Math.abs(denom) < EPS;
    var kappa = degenerate ? 0 : (po - pe) / denom;
    return {
      n: n,
      diag: diag,
      disagree: n - diag,
      rowSums: rowSums,
      colSums: colSums,
      po: po,
      pe: pe,
      kappa: kappa,
      degenerate: degenerate
    };
  }

  function quantile(sortedArr, q) {
    if (sortedArr.length === 0) return 0;
    var pos = (sortedArr.length - 1) * q;
    var base = Math.floor(pos);
    var rest = pos - base;
    if (base + 1 < sortedArr.length) {
      return sortedArr[base] + rest * (sortedArr[base + 1] - sortedArr[base]);
    }
    return sortedArr[base];
  }

  function bootstrapKappaCI(matrix, opts) {
    var options = opts || {};
    var seed = Number.isFinite(options.seed) ? Math.floor(options.seed) : DEFAULT_SEED;
    var resamples = Number.isFinite(options.resamples)
      ? Math.max(100, Math.min(10000, Math.floor(options.resamples)))
      : DEFAULT_BOOTSTRAPS;

    var k = matrix.length;
    var cells = [];
    var n = 0;
    for (var r = 0; r < k; r++) {
      for (var c = 0; c < k; c++) {
        var cnt = matrix[r][c];
        if (cnt > 0) {
          cells.push([r, c, cnt]);
          n += cnt;
        }
      }
    }

    /* Fast exact path: single populated cell => every resample is identical */
    if (cells.length === 1) {
      var singleDeg = cells[0][0] === cells[0][1];
      var val = singleDeg ? 0 : 0;
      return {
        seed: seed,
        resamples: resamples,
        low: val,
        high: val,
        degenerateResamples: singleDeg ? resamples : 0
      };
    }

    /* Flatten cumulative cell weights for fast index sampling */
    var cum = [];
    var acc = 0;
    for (var i = 0; i < cells.length; i++) {
      acc += cells[i][2];
      cum.push(acc);
    }

    var rng = mulberry32(seed);
    var samples = new Array(resamples);
    var degCount = 0;
    var rowSums = new Array(k);
    var colSums = new Array(k);

    for (var b = 0; b < resamples; b++) {
      var diag = 0;
      for (var z = 0; z < k; z++) {
        rowSums[z] = 0;
        colSums[z] = 0;
      }
      for (var s = 0; s < n; s++) {
        var draw = Math.floor(rng() * n);
        var idx = 0;
        while (draw >= cum[idx]) idx++;
        var rr = cells[idx][0];
        var cc = cells[idx][1];
        rowSums[rr]++;
        colSums[cc]++;
        if (rr === cc) diag++;
      }
      var po = diag / n;
      var pe = 0;
      for (var t = 0; t < k; t++) {
        pe += (rowSums[t] / n) * (colSums[t] / n);
      }
      var denom = 1 - pe;
      if (Math.abs(denom) < EPS) {
        samples[b] = 0;
        degCount++;
      } else {
        samples[b] = (po - pe) / denom;
      }
    }

    samples.sort(function (x, y) { return x - y; });
    return {
      seed: seed,
      resamples: resamples,
      low: quantile(samples, 0.025),
      high: quantile(samples, 0.975),
      degenerateResamples: degCount
    };
  }

  function interpretKappa(stats) {
    if (stats.degenerate) {
      return {
        band: 'Degenerate (p_e = 1.000)',
        tone: 'warn',
        paradox: true,
        summary: 'Degenerate prevalence / constant-label paradox: p_o = 1.000 and p_e = 1.000 collapse the denominator (1 - p_e) to 0, so κ = 0.000 by convention. Agreement looks perfect, but the rater pair never used a second class — pair stability with negative controls (as in CS 07).'
      };
    }

    var k = stats.kappa;
    var band;
    var tone;
    if (k < 0) {
      band = 'Poor (worse than chance)';
      tone = 'bad';
    } else if (k <= 0.20) {
      band = 'Slight agreement';
      tone = 'bad';
    } else if (k <= 0.40) {
      band = 'Fair agreement';
      tone = 'warn';
    } else if (k <= 0.60) {
      band = 'Moderate agreement';
      tone = 'info';
    } else if (k <= 0.80) {
      band = 'Substantial agreement';
      tone = 'ok';
    } else {
      band = 'Almost perfect agreement';
      tone = 'ok';
    }

    var gap = stats.po - stats.kappa;
    if (stats.po >= 0.80 && k < 0.45) {
      return {
        band: band + ' (prevalence paradox)',
        tone: 'info',
        paradox: true,
        summary: 'High raw agreement (p_o = ' + stats.po.toFixed(3) + ') paired with low κ = ' + k.toFixed(3) + ' (Δ = ' + gap.toFixed(3) + '). Skewed class marginals inflate chance agreement (p_e = ' + stats.pe.toFixed(3) + '). Report p_o, p_e, and class counts alongside κ so a rare class is not masked.'
      };
    }

    var msg;
    if (k < 0) {
      msg = 'Agreement (' + stats.po.toFixed(3) + ') falls below what chance alone predicts (' + stats.pe.toFixed(3) + '). Check for inverted labels or conflicting rubrics.';
    } else if (k <= 0.20) {
      msg = 'Barely above chance (p_o = ' + stats.po.toFixed(3) + ' vs p_e = ' + stats.pe.toFixed(3) + '). Tighten rubric definitions before gating production decisions.';
    } else if (k <= 0.40) {
      msg = 'Modest chance-corrected agreement (p_o = ' + stats.po.toFixed(3) + ', p_e = ' + stats.pe.toFixed(3) + '). Inspect off-diagonal disagreements before relying on this judge.';
    } else if (k <= 0.60) {
      msg = 'Moderate chance-corrected agreement (p_o = ' + stats.po.toFixed(3) + ', p_e = ' + stats.pe.toFixed(3) + '). Useful for triage, but calibrate further for release-blocking gates.';
    } else if (k <= 0.80) {
      msg = 'Substantial chance-corrected agreement (p_o = ' + stats.po.toFixed(3) + ', p_e = ' + stats.pe.toFixed(3) + '). Verify discrimination on known-bad negatives before trusting in production.';
    } else {
      msg = 'Almost perfect chance-corrected agreement (p_o = ' + stats.po.toFixed(3) + ', p_e = ' + stats.pe.toFixed(3) + '). Still run an adversarial / negative-control check to confirm class coverage.';
    }

    return {
      band: band,
      tone: tone,
      paradox: false,
      summary: msg
    };
  }

  function evaluateMatrix(matrix, labels, options) {
    var v = validateMatrix(matrix, labels);
    var stats = computeKappaFromMatrix(v.matrix);
    var ci = bootstrapKappaCI(v.matrix, options);
    var interp = interpretKappa(stats);

    var prevalenceIndex = null;
    var biasIndex = null;
    if (v.k === 2) {
      prevalenceIndex = Math.abs(v.matrix[0][0] - v.matrix[1][1]) / v.n;
      biasIndex = Math.abs(v.matrix[0][1] - v.matrix[1][0]) / v.n;
    }

    return {
      schema: SCHEMA,
      k: v.k,
      n: stats.n,
      labels: v.labels,
      matrix: v.matrix,
      rowSums: stats.rowSums,
      colSums: stats.colSums,
      diag: stats.diag,
      disagree: stats.disagree,
      po: stats.po,
      pe: stats.pe,
      kappa: stats.kappa,
      degenerate: stats.degenerate,
      ci: ci,
      ciExcludesZero: ci.low > 0 ? 'above-chance' : ci.high < 0 ? 'below-chance' : 'includes-zero',
      prevalenceIndex: prevalenceIndex,
      biasIndex: biasIndex
    };
  }

  function evaluateColumns(text, options) {
    var parsed = parseLabelColumns(text, options);
    var res = evaluateMatrix(parsed.matrix, parsed.labels, options);
    res.headerSkipped = parsed.headerSkipped;
    return res;
  }

  var api = {
    SCHEMA: SCHEMA,
    DEFAULT_SEED: DEFAULT_SEED,
    DEFAULT_BOOTSTRAPS: DEFAULT_BOOTSTRAPS,
    PRESETS: PRESETS,
    parseLabelColumns: parseLabelColumns,
    validateMatrix: validateMatrix,
    computeKappaFromMatrix: computeKappaFromMatrix,
    bootstrapKappaCI: bootstrapKappaCI,
    interpretKappa: interpretKappa,
    evaluateMatrix: evaluateMatrix,
    evaluateColumns: evaluateColumns
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    global.KappaCalc = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
