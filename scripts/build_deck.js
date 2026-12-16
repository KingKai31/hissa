// Build the hissa competition submission deck (6 slides).
// Design: plain, no gradients/shadows/icons. Cambria headings, Calibri body.
const pptxgen = require("pptxgenjs");
const path = require("path");

const IMG = (p) => path.join(__dirname, "..", "docs", "screenshots", "deck", p);

const WHITE = "FFFFFF";
const BLACK = "000000";
const BODY = "111111";
const NAVY = "1B2A41";
const GREY = "666666";
const BORDER_GREY = "CCCCCC";

const pptx = new pptxgen();
pptx.defineLayout({ name: "HISSA", width: 13.33, height: 7.5 });
pptx.layout = "HISSA";

const MARGIN = 0.6;
const PAGE_W = 13.33;
const PAGE_H = 7.5;
const TITLE_X = MARGIN;
const TITLE_Y = MARGIN;
const TITLE_W = PAGE_W - 2 * MARGIN;
const TITLE_H = 1.1; // tall enough for a two-line title (slide 4); keeps title's top y and font size identical across all six slides
const CONTENT_Y = TITLE_Y + TITLE_H + 0.2; // 1.9, uniform across all six slides
const CONTENT_BOTTOM = PAGE_H - MARGIN; // 6.9
const COL_LEFT_X = MARGIN;
const COL_LEFT_W = 6.67;
const GUTTER = 0.4;
const COL_RIGHT_X = COL_LEFT_X + COL_LEFT_W + GUTTER; // 7.67
const COL_RIGHT_W = PAGE_W - MARGIN - COL_RIGHT_X; // ~5.06

function addBase(slide) {
  slide.background = { color: WHITE };
}

function addTitle(slide, text) {
  slide.addText(text, {
    x: TITLE_X,
    y: TITLE_Y,
    w: TITLE_W,
    h: TITLE_H,
    fontFace: "Cambria",
    fontSize: 30,
    bold: true,
    color: BLACK,
    align: "left",
    valign: "top",
    margin: 0,
  });
}

// bullets: array of strings. Renders as dash-prefixed paragraphs, left aligned,
// with space-after between paragraphs (no round bullet glyphs).
function bodyParas(bullets, opts = {}) {
  const fontSize = opts.fontSize || 15;
  return bullets.map((t) => ({
    text: t,
    options: {
      fontFace: "Calibri",
      fontSize,
      color: BODY,
      align: "left",
      breakLine: true,
      paraSpaceAfter: 10,
      bullet: { characterCode: "2013", indent: 18 },
    },
  }));
}

function addBodyBox(slide, bullets, x, y, w, h, opts = {}) {
  slide.addText(bodyParas(bullets, opts), {
    x,
    y,
    w,
    h,
    valign: "top",
    lineSpacingMultiple: 1.15,
    margin: 0,
  });
}

// Adds an image sized to width w (inches), preserving aspect from pxW/pxH,
// with a thin 0.75pt grey border rectangle, no shadow, no rounding.
function addBorderedImage(slide, file, pxW, pxH, x, y, w) {
  const h = (w * pxH) / pxW;
  slide.addImage({ path: file, x, y, w, h });
  slide.addShape(pptx.ShapeType.rect, {
    x,
    y,
    w,
    h,
    fill: { type: "none" },
    line: { color: BORDER_GREY, width: 0.75 },
  });
  return h;
}

function addCaption(slide, text, x, y, w) {
  slide.addText(text, {
    x,
    y,
    w,
    h: 0.3,
    fontFace: "Calibri",
    fontSize: 10,
    color: GREY,
    align: "left",
    valign: "top",
    margin: 0,
  });
}

// ---------------------------------------------------------------- SLIDE 1
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(
    s,
    "Approval is automated. Checking the names is not."
  );

  const bullets1 = [
    "Since February 2026, Karnataka approves an inheritance mutation automatically on the sixteenth day when nobody objects.",
    "What that automates is the approval. It does not resolve a conflict between the family's documents, or settle a question the law leaves open.",
    "Hissa prepares the evidence for that question, and cites the provision behind every position it takes.",
    "Where the law or the papers do not settle the matter, it stops and names what would settle it.",
    "It never states what portion of the land anyone holds.",
  ];
  addBodyBox(s, bullets1, COL_LEFT_X, CONTENT_Y, PAGE_W - 2 * MARGIN, 2.9);

  // Diagram: 5 equal boxes, lower half, connected by thin plain arrows.
  const labels = [
    "The family's documents",
    "What happened, and when",
    "What each paper supports",
    "Four states of a claim",
    "An evidence pack, or a named stop",
  ];
  const diagY = 4.95;
  const boxH = 1.1;
  const totalW = PAGE_W - 2 * MARGIN;
  const arrowW = 0.3;
  const n = labels.length;
  const boxW = (totalW - arrowW * (n - 1)) / n;

  let x = MARGIN;
  const boxXs = [];
  for (let i = 0; i < n; i++) {
    boxXs.push(x);
    s.addShape(pptx.ShapeType.rect, {
      x,
      y: diagY,
      w: boxW,
      h: boxH,
      fill: { color: WHITE },
      line: { color: NAVY, width: 1 },
      shadow: { type: "none" },
    });
    s.addText(labels[i], {
      x: x + 0.05,
      y: diagY,
      w: boxW - 0.1,
      h: boxH,
      fontFace: "Calibri",
      fontSize: 11,
      color: BODY,
      align: "center",
      valign: "middle",
    });
    if (i < n - 1) {
      s.addShape(pptx.ShapeType.line, {
        x: x + boxW,
        y: diagY + boxH / 2,
        w: arrowW,
        h: 0,
        line: { color: BLACK, width: 1, endArrowType: "triangle" },
      });
    }
    x += boxW + arrowW;
  }

  s.addText("Unknown · Supported · Contradicted · Contested", {
    x: boxXs[3],
    y: diagY + boxH + 0.08,
    w: boxW,
    h: 0.3,
    fontFace: "Calibri",
    fontSize: 10,
    color: GREY,
    align: "center",
    valign: "top",
  });
}

// ---------------------------------------------------------------- SLIDE 2
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "A name is kept as its document spells it");

  const bullets2 = [
    "The documents come from the family.",
    "Each claim attaches to a dated event, such as a death, rather than to the document that mentions it.",
    "The rule applied is the one in force on the date that event is alleged to have happened. A time limit the office runs is counted from the date the office recorded it – a different date.",
    "Labels are read in Kannada and in Devanagari, and a name is kept exactly as its document spells it. Two spellings are never merged on their own, because the difference is sometimes two people.",
    "The screens work in English, Kannada and Marathi. Text quoted from an Act is left as printed.",
  ];
  addBodyBox(s, bullets2, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, CONTENT_BOTTOM - CONTENT_Y, { fontSize: 14 });

  const gap = 0.2;
  const wEn = 3.3;
  const wKn = COL_RIGHT_W - wEn - gap;
  const imgY = CONTENT_Y + 0.3;
  const hEn = addBorderedImage(s, IMG("slide2_en.png"), 980, 180, COL_RIGHT_X, imgY, wEn);
  const hKn = addBorderedImage(s, IMG("slide2_kn.png"), 390, 260, COL_RIGHT_X + wEn + gap, imgY, wKn);
  const maxH = Math.max(hEn, hKn);
  addCaption(
    s,
    "The same case in English and in Kannada. Quoted law stays in the language of the Act.",
    COL_RIGHT_X,
    imgY + maxH + 0.12,
    COL_RIGHT_W
  );
}

// ---------------------------------------------------------------- SLIDE 3
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "An agent cannot write the conclusion");

  const bullets3 = [
    "Agents read the documents and draft text. They cannot write a conclusion.",
    "Which rule applies, whether the evidence supports a claim, and whether to stop are decided by fixed code, and the same inputs and rule versions replay to the same decision.",
    "That boundary sits in the interface between them, not in an instruction to a model. No model was trained for this.",
    "Thirteen named conditions can pause a case, and it resumes only when a machine can check that the condition is met.",
    "A case ends in one of four ways: completed, withdrawn, refused, referred. A pause is not an ending.",
  ];
  addBodyBox(s, bullets3, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, CONTENT_BOTTOM - CONTENT_Y, { fontSize: 14 });

  const w = COL_RIGHT_W;
  const h = addBorderedImage(s, IMG("slide3_paused.png"), 1440, 710, COL_RIGHT_X, CONTENT_Y, w);
  addCaption(
    s,
    "A paused case, showing the named condition that would resume it.",
    COL_RIGHT_X,
    CONTENT_Y + h + 0.12,
    COL_RIGHT_W
  );
}

// ---------------------------------------------------------------- SLIDE 4
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "One person filing is normal. One person taking everything is not.");

  const bullets4 = [
    "A packet naming one person as the only successor is refused unless a registered relinquishment or a court order is on file. One person merely filing the application is ordinary and is not refused.",
    "A licensed document writer in Solapur named married daughters as particularly vulnerable to being dropped, when someone assumes marriage ended their claim.",
    "A contradiction between two documents is carried as a contradiction and never averaged into one answer; a claim resting on something contradicted stays marked as such.",
    "A family member may attest to a transcription, a translation, something they know, an identity, a consent or a receipt – never to what the law makes of those facts.",
    "A refusal names its reason, its code and the provision, and where a further document would settle it, that document. A conflict between two papers does not invent one.",
  ];
  addBodyBox(s, bullets4, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, CONTENT_BOTTOM - CONTENT_Y, { fontSize: 13 });

  const w = COL_RIGHT_W;
  const h = addBorderedImage(s, IMG("slide4_pack.png"), 980, 350, COL_RIGHT_X, CONTENT_Y, w);
  addCaption(
    s,
    "The evidence pack, with the provision each position rests on.",
    COL_RIGHT_X,
    CONTENT_Y + h + 0.12,
    COL_RIGHT_W
  );
}

// ---------------------------------------------------------------- SLIDE 5
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "The counts are in the repository");

  const rows = [
    {
      fig: "38",
      text:
        "legal records read from the consolidated Acts: 32 executable rules carrying commencement dates, 2 negative findings, and 4 that refuse because no commencement date is printed.",
    },
    {
      fig: "36",
      text:
        "states and union territories registered. Karnataka is loaded. The other 35, Maharashtra among them, refuse by name with the provision and the settling document.",
    },
    { fig: "9", text: "evidence qualities, 13 pause conditions, 4 ways a case can end." },
    { fig: "8", text: "build gates fail the commit." },
    { fig: "530", text: "tests pass locally." },
  ];

  const rowY0 = CONTENT_Y;
  const figW = 1.7;
  const textX = MARGIN + figW + 0.25;
  const textW = PAGE_W - MARGIN - textX;
  let y = rowY0;
  const rowHs = [0.85, 0.85, 0.7, 0.7, 0.7];
  rows.forEach((r, i) => {
    const rh = rowHs[i];
    s.addText(r.fig, {
      x: MARGIN,
      y,
      w: figW,
      h: rh,
      fontFace: "Cambria",
      fontSize: 44,
      bold: true,
      color: NAVY,
      align: "left",
      valign: "middle",
      margin: 0,
    });
    s.addText(r.text, {
      x: textX,
      y,
      w: textW,
      h: rh,
      fontFace: "Calibri",
      fontSize: 15,
      color: BODY,
      align: "left",
      valign: "middle",
      margin: 0,
    });
    y += rh;
  });

  // Sixth line, no leading figure.
  s.addText(
    "One real signed Karnataka land record was checked field by field: 9 fields came out wrong or missing, and 3 could not be represented at all.",
    {
      x: MARGIN,
      y: y + 0.15,
      w: PAGE_W - 2 * MARGIN,
      h: 0.5,
      fontFace: "Calibri",
      fontSize: 14,
      color: BODY,
      align: "left",
      valign: "top",
      margin: 0,
    }
  );

  s.addText("github.com/KingKai31/hissa", {
    x: MARGIN,
    y: PAGE_H - MARGIN - 0.3,
    w: PAGE_W - 2 * MARGIN,
    h: 0.3,
    fontFace: "Calibri",
    fontSize: 10,
    color: GREY,
    align: "left",
    valign: "top",
    margin: 0,
  });
}

// ---------------------------------------------------------------- SLIDE 6
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "The people who handle these files changed the build");

  const bullets6 = [
    "A practising advocate in Solapur corrected the refusal: it now fires on the claim that one person is the only successor, not on who filed the application.",
    "No family, office, lender or revenue officer has used it. The four cases shown here are demonstration cases.",
    "The document writer families reach first wants the warning before he writes: this paper is missing, these two names do not match, this person is not accounted for.",
    "Both corrected the law itself: the sixteenth-day approval is Karnataka's, and Solapur runs e-Hakk on 30 days undisputed and 365 disputed.",
    "He will not rely on any machine-written position without the provision, the date of the rule, what is uncertain, and a way to correct it – because his own responsibility does not pass to software. That sentence is why the output is evidence and a named stop, never advice.",
  ];
  addBodyBox(s, bullets6, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, CONTENT_BOTTOM - CONTENT_Y, { fontSize: 12.5 });

  const w = COL_RIGHT_W;
  const h = addBorderedImage(s, IMG("slide6_list.png"), 980, 375, COL_RIGHT_X, CONTENT_Y + 1.0, w);
  addCaption(
    s,
    "Four demonstration cases, each labelled with where it stands.",
    COL_RIGHT_X,
    CONTENT_Y + 1.0 + h + 0.12,
    COL_RIGHT_W
  );
}

pptx.writeFile({ fileName: path.join(__dirname, "..", "docs", "hissa.pptx") }).then(() => {
  console.log("written");
});
