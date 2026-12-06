"use strict";

const fs = require("node:fs");
const { mathjax } = require("mathjax-full/js/mathjax.js");
const { TeX } = require("mathjax-full/js/input/tex.js");
const { SVG } = require("mathjax-full/js/output/svg.js");
const { liteAdaptor } = require("mathjax-full/js/adaptors/liteAdaptor.js");
const { RegisterHTMLHandler } = require("mathjax-full/js/handlers/html.js");
require("mathjax-full/js/input/tex/ams/AmsConfiguration.js");

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const math = mathjax.document("", {
  InputJax: new TeX({
    packages: ["base", "ams"],
    maxBuffer: 4096,
    maxMacros: 1000,
  }),
  OutputJax: new SVG({ fontCache: "none" }),
});

const input = JSON.parse(fs.readFileSync(0, "utf8"));
const results = input.map((formula) => {
  try {
    const markup = adaptor.outerHTML(math.convert(formula, { display: false }));
    if (markup.includes("data-mjx-error") || markup.includes('data-mml-node="merror"')) {
      return { error: "MathJax could not parse the equation" };
    }
    const svg = markup.match(/<svg\b[\s\S]*<\/svg>/);
    if (!svg) return { error: "MathJax returned no equation" };
    return {
      svg: svg[0].replace(/currentColor/g, "#141414").replace(
        /(width|height)="([\d.]+)ex"/g,
        (_match, attribute, amount) => `${attribute}="${(Number(amount) * 8).toFixed(3)}px"`,
      ),
    };
  } catch {
    return { error: "Equation could not be typeset" };
  }
});
process.stdout.write(JSON.stringify(results));
