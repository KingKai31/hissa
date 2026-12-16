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
const SLIDE_NUM_GREY = "999999";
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
const TITLE_H = 0.6; // every title now fits on one line; identical top y, size, box on all six
const CONTENT_Y = TITLE_Y + TITLE_H + 0.3; // 1.5, uniform across all six slides
const CONTENT_BOTTOM = PAGE_H - MARGIN; // 6.9
const COL_LEFT_X = MARGIN;
const COL_LEFT_W = 6.67;
const GUTTER = 0.4;
const COL_RIGHT_X = COL_LEFT_X + COL_LEFT_W + GUTTER; // 7.67
const COL_RIGHT_W = PAGE_W - MARGIN - COL_RIGHT_X; // ~5.06
const IMG_Y = CONTENT_Y; // every screenshot starts at the same top y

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

// bullets: array of strings. Plain left-aligned paragraphs, no bullet glyph,
// separated by paragraph spacing (avoids a lone dash reading as a floating hyphen).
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

function addSlideNumber(slide, n) {
  slide.addText(String(n), {
    x: PAGE_W - MARGIN - 0.5,
    y: PAGE_H - 0.42,
    w: 0.5,
    h: 0.28,
    fontFace: "Calibri",
    fontSize: 9,
    color: SLIDE_NUM_GREY,
    align: "right",
    valign: "bottom",
    margin: 0,
  });
}

// ---------------------------------------------------------------- SLIDE 1
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "Approval is automated. Checking the names is not.");

  const bullets1 = [
    "Since February 2026, Karnataka approves an inheritance mutation automatically on the sixteenth day when nobody objects.",
    "What that automates is the approval. It does not resolve a conflict between the family's documents, or settle a question the law leaves open.",
    "Hissa prepares the evidence for that question, and cites the provision behind every position it takes.",
    "Where the law or the papers do not settle the matter, it stops and names what would settle it.",
    "It never states what portion of the land anyone holds.",
  ];
  // Same text measure (column width) as every other slide; the diagram alone uses the full width.
  addBodyBox(s, bullets1, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, 3.1);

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
  const arrowW = 0.12;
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
      x: x + 0.04,
      y: diagY,
      w: boxW - 0.08,
      h: boxH,
      fontFace: "Calibri",
      fontSize: 10.5,
      color: BODY,
      align: "center",
      valign: "middle",
      margin: 0,
      autoFit: false,
      wrap: true,
    });
    if (i < n - 1) {
      s.addShape(pptx.ShapeType.line, {
        x: x + boxW,
        y: diagY + boxH / 2,
        w: arrowW,
        h: 0,
        line: { color: NAVY, width: 1.5, endArrowType: "triangle" },
      });
    }
    x += boxW + arrowW;
  }

  // Centred under the whole row (doesn't fit on one line centred under a single box).
  s.addText("Unknown · Supported · Contradicted · Contested", {
    x: MARGIN,
    y: diagY + boxH + 0.08,
    w: totalW,
    h: 0.3,
    fontFace: "Calibri",
    fontSize: 10,
    color: GREY,
    align: "center",
    valign: "top",
    margin: 0,
  });

  addSlideNumber(s, 1);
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

  // One crop only: the Kannada condition box, with its quoted English text still visible,
  // as large as the right column allows.
  const h = addBorderedImage(s, IMG("slide2_kn.png"), 390, 260, COL_RIGHT_X, IMG_Y, COL_RIGHT_W);
  addCaption(
    s,
    "The same screen in Kannada. Text quoted from an Act is left as printed.",
    COL_RIGHT_X,
    IMG_Y + h + 0.12,
    COL_RIGHT_W
  );

  addSlideNumber(s, 2);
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

  // Recropped to the case heading, the conclusion sentence and the pause box only.
  const h = addBorderedImage(s, IMG("slide3_paused.png"), 980, 550, COL_RIGHT_X, IMG_Y, COL_RIGHT_W);
  addCaption(
    s,
    "A paused case, showing the named condition that would resume it.",
    COL_RIGHT_X,
    IMG_Y + h + 0.12,
    COL_RIGHT_W
  );

  addSlideNumber(s, 3);
}

// ---------------------------------------------------------------- SLIDE 4
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "One person filing is normal. Taking everything is not.");

  const bullets4 = [
    "A packet naming one person as the only successor is refused unless a registered relinquishment or a court order is on file. One person merely filing the application is ordinary and is not refused.",
    "A licensed document writer in Solapur named married daughters as particularly vulnerable to being dropped, when someone assumes marriage ended their claim.",
    "A contradiction between two documents is carried as a contradiction and never averaged into one answer; a claim resting on something contradicted stays marked as such.",
    "A family member may attest to a transcription, a translation, something they know, an identity, a consent or a receipt – never to what the law makes of those facts.",
    "A refusal names its reason, its code and the provision, and where a further document would settle it, that document. A conflict between two papers does not invent one.",
  ];
  addBodyBox(s, bullets4, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, CONTENT_BOTTOM - CONTENT_Y, { fontSize: 13 });

  // Recropped to end on the card's own clean bottom edge, not the dashed box below it.
  const h = addBorderedImage(s, IMG("slide4_pack.png"), 980, 340, COL_RIGHT_X, IMG_Y, COL_RIGHT_W);
  addCaption(
    s,
    "A refusal, with the provision it rests on and the document that would settle it.",
    COL_RIGHT_X,
    IMG_Y + h + 0.12,
    COL_RIGHT_W
  );

  addSlideNumber(s, 4);
}

// ---------------------------------------------------------------- SLIDE 5
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "The counts are in the repository");

  const FIG_SIZE = 44; // per spec
  const INLINE_SIZE = 26; // large, but set inline within a sentence rather than a standalone row
  const ROW_H = 0.78;
  const GAP = 0.08;

  const figW = 1.5;
  const textX = MARGIN + figW + 0.25;
  const textW = PAGE_W - MARGIN - textX;

  function figRow(y, fig, text) {
    s.addText(fig, {
      x: MARGIN,
      y,
      w: figW,
      h: ROW_H,
      fontFace: "Cambria",
      fontSize: FIG_SIZE,
      bold: true,
      color: NAVY,
      align: "left",
      valign: "middle",
      margin: 0,
    });
    s.addText(text, {
      x: textX,
      y,
      w: textW,
      h: ROW_H,
      fontFace: "Calibri",
      fontSize: 14,
      color: BODY,
      align: "left",
      valign: "middle",
      margin: 0,
    });
  }

  let y = CONTENT_Y;
  figRow(
    y,
    "38",
    "legal records read from the consolidated Acts: 32 executable rules carrying commencement dates, 2 negative findings, and 4 that refuse because no commencement date is printed."
  );
  y += ROW_H + GAP;
  figRow(
    y,
    "36",
    "states and union territories registered. Karnataka is loaded. The other 35, Maharashtra among them, refuse by name with the provision and the settling document."
  );
  y += ROW_H + GAP;

  // All three figures large and navy, inline in one row (keeps the column's row count,
  // and so its vertical budget, the same as the rows above and below).
  s.addText(
    [
      { text: "9", options: { fontFace: "Cambria", fontSize: INLINE_SIZE, bold: true, color: NAVY } },
      { text: " evidence qualities, ", options: { fontFace: "Calibri", fontSize: 14, color: BODY } },
      { text: "13", options: { fontFace: "Cambria", fontSize: INLINE_SIZE, bold: true, color: NAVY } },
      { text: " pause conditions, ", options: { fontFace: "Calibri", fontSize: 14, color: BODY } },
      { text: "4", options: { fontFace: "Cambria", fontSize: INLINE_SIZE, bold: true, color: NAVY } },
      { text: " ways a case can end.", options: { fontFace: "Calibri", fontSize: 14, color: BODY } },
    ],
    {
      x: textX,
      y,
      w: textW,
      h: ROW_H,
      valign: "middle",
      margin: 0,
      lineSpacingMultiple: 1.1,
    }
  );
  y += ROW_H + GAP;

  figRow(y, "8", "build gates fail the commit.");
  y += ROW_H + GAP;
  figRow(y, "530", "tests pass locally.");
  y += ROW_H + GAP;
  figRow(
    y,
    "1",
    "real signed Karnataka land record was checked field by field: 9 fields came out wrong or missing, and 3 could not be represented at all."
  );
  y += ROW_H + GAP;

  s.addText("github.com/KingKai31/hissa", {
    x: MARGIN,
    y,
    w: PAGE_W - 2 * MARGIN,
    h: 0.3,
    fontFace: "Calibri",
    fontSize: 10,
    color: GREY,
    align: "left",
    valign: "top",
    margin: 0,
  });

  addSlideNumber(s, 5);
}

// ---------------------------------------------------------------- SLIDE 6
{
  const s = pptx.addSlide();
  addBase(s);
  addTitle(s, "The people who handle these files changed the build");

  // Reordered: "No family, office..." moved from 2nd to 4th position, between the
  // e-Hakk line and the final line, rather than interrupting the first two. Words unchanged.
  const bullets6 = [
    "A practising advocate in Solapur corrected the refusal: it now fires on the claim that one person is the only successor, not on who filed the application.",
    "The document writer families reach first wants the warning before he writes: this paper is missing, these two names do not match, this person is not accounted for.",
    "Both corrected the law itself: the sixteenth-day approval is Karnataka's, and Solapur runs e‑Hakk on 30 days undisputed and 365 disputed.",
    "No family, office, lender or revenue officer has used it. The four cases shown here are demonstration cases.",
    "He will not rely on any machine-written position without the provision, the date of the rule, what is uncertain, and a way to correct it – because his own responsibility does not pass to software. That sentence is why the output is evidence and a named stop, never advice.",
  ];
  addBodyBox(s, bullets6, COL_LEFT_X, CONTENT_Y, COL_LEFT_W, CONTENT_BOTTOM - CONTENT_Y, { fontSize: 12.5 });

  // Recropped with more room to the right of the "Stage: ..." column.
  const h = addBorderedImage(s, IMG("slide6_list.png"), 1030, 375, COL_RIGHT_X, IMG_Y, COL_RIGHT_W);
  addCaption(
    s,
    "Four demonstration cases, each labelled with where it stands.",
    COL_RIGHT_X,
    IMG_Y + h + 0.12,
    COL_RIGHT_W
  );

  addSlideNumber(s, 6);
}

pptx.writeFile({ fileName: path.join(__dirname, "..", "docs", "hissa.pptx") }).then(() => {
  console.log("written");
});
