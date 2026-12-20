// Results part of the merged talk, following the restructured version of the talk (2026-11-29): its order,
// "4. Results: ..." titles, short text, T / G notation. On top: faces/degree terms, redrawn figures, outline,
// summary and limitations cards. Replaces build_deck.js for this talk.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

// paths from this folder, so a fresh clone builds the same deck
const FIG = path.join(__dirname, "..", "sweep_figures", "slides");
const OUT = process.env.STATIC ? path.join(__dirname, "static", "Presentation_Results_Ants_Digging.pptx")
  : path.join(__dirname, "..", "..", "Slides", "Presentation_Results_Ants_Digging.pptx");
const fig = (name) => {
  const local = path.join(__dirname, "static", "figures", name);
  return fs.existsSync(local) ? local : path.join(FIG, name);
};

// Office's default palette, so it sits next to the team's earlier decks.
const THEME = {
  name: "Ants Digging",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "000000", lt1: "FFFFFF", dk2: "44546A", lt2: "E7E6E6",
    accent1: "4472C4", accent2: "ED7D31", accent3: "A5A5A5", accent4: "FFC000", accent5: "5B9BD5", accent6: "70AD47",
    hlink: "0563C1", folHlink: "954F72",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Termite Digging: Sweep Results";
pres.author = "Henry Yip, Pierre Naguib, Ondrej Skrna";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "Title",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.9, y: 2.45, w: 11.53, h: 1.3, fontSize: 54,
                                align: "center", valign: "bottom", color: C.text1 }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 0.9, y: 3.85, w: 11.53, h: 1.2, fontSize: 24,
                                align: "center", valign: "top", color: C.text1 }, text: "" } },
  ],
});

pres.defineSlideMaster({
  title: "Title only",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.9, y: 0.52, w: 11.53, h: 0.88, fontSize: 40,
                                align: "left", valign: "middle", color: C.text1 }, text: "" } },
    { placeholder: { options: { name: "source", type: "body", x: 0.15, y: 7.0, w: 9.5, h: 0.4, fontSize: 10,
                                align: "left", valign: "bottom", color: C.text2 }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 6.95, w: 0.7, h: 0.4, fontSize: 12, color: "7F7F7F", align: "right" },
});

const BODY = { x: 0.9, y: 1.55, w: 11.53, fontSize: 22, color: C.text1, paraSpaceAfter: 8, valign: "top",
               isTextBox: true };

function bullets(items, opts = {}) {
  // items: strings, or [text, level] pairs for sub-points
  return items.map((it, k) => {
    const [text, level] = Array.isArray(it) ? it : [it, 0];
    const o = { bullet: true, indentLevel: level, fontSize: level ? 20 : 22 };
    if (k < items.length - 1) o.breakLine = true;
    return { text, options: o };
  });
}

function kicker(s, text) {
  // the merged talk's section label above the statement title, as in the restructured talk
  s.addText(text, { x: 0.9, y: 0.2, w: 11.53, h: 0.34, fontSize: 16, color: C.accent1, valign: "bottom",
                    isTextBox: true });
}

function slide(title, source, notes) {
  const s = pres.addSlide({ masterName: "Title only" });
  s.addText(title, { placeholder: "title" });
  if (source) s.addText(source, { placeholder: "source" });
  if (notes) s.addNotes(notes);
  return s;
}

function heading(s, text, x, y, w, align = "left") {
  s.addText(text, { x, y, w, h: 0.35, fontSize: 16, bold: true, color: C.text1, align, isTextBox: true, margin: 0 });
}

function badge(s, text, x, y, d = 0.46) {
  // the numbered circle used on the outline and the limitations
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: C.accent1 }, line: { color: C.accent1 } });
  s.addText(text, { x, y, w: d, h: d, fontSize: 18, bold: true, color: C.background1, align: "center",
                    valign: "middle", margin: 0, isTextBox: true });
}

function card(s, x, y, w, h) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: "F2F2F2" },
                                              line: { color: "F2F2F2" } });
}

function framed(s, name, x, y, w, h, altText) {
  s.addImage({ path: fig(name), x, y, w, h, altText });
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, line: { color: "D9D9D9", width: 0.75 } });
}

function caption(s, text, x, y, w) {
  s.addText(text, { x, y, w, h: 0.4, fontSize: 14, color: "595959", align: "center", isTextBox: true });
}

// The restructured talk's arrow bullet (Wingdings in its file)
const ARROW = { bullet: { characterCode: "27A2" } };

function lines(items, size = 22) {
  // items: [text, kind] with kind "dot", "arrow", "none" or "sub"
  return items.map(([text, kind], k) => {
    const o = { fontSize: size };
    if (kind === "dot") o.bullet = true;
    if (kind === "sub") { o.bullet = true; o.indentLevel = 1; }
    if (kind === "arrow") Object.assign(o, ARROW);
    if (k < items.length - 1) o.breakLine = true;
    return { text, options: o };
  });
}

function textBox(s, items, x, y, w, h, gap = 6) {
  s.addText(lines(items), { x, y, w, h, color: C.text1, paraSpaceAfter: gap, valign: "top", isTextBox: true });
}

const MEAN = "Line = mean, band = 1 standard deviation either side";
const STILL = process.env.STATIC;

// Outline, in the restructured talk's order
{
  const s = slide("Outline", "",
    "What this part covers, in order. Dig time T is the number of steps a termite needs to dig one cell: 1 is " +
    "fast, 1000 slow. In one sentence, the main result: the slower termites dig, the more meshed their tunnels. " +
    "A face is a soil pillar enclosed by tunnels, counted as edges - nodes + 1 of the tunnel graph, the same faces " +
    "that meshedness counts; pillars of only 1 or 2 cells are not counted. We used to call them loops; they are " +
    "not the self-loops of the earlier presentation, though a self-loop also encloses soil and counts as one face.");
  kicker(s, "4. Results");
  const topics = [
    ["thumb_fastslow.png", "Fast and slow digging", "Middle of a fast and a slow colony side by side."],
    ["thumb_trap.png", "Two trapped termites and busy tunnel ends", "Two trapped termites forking beside a busy end."],
    ["thumb_chambers.png", "More chambers and junctions", "Tunnel graphs of a fast and a slow run, chambers as dark dots."],
    ["thumb_faces.png", "Faces and meshedness", "Fast and slow colony, soil enclosed by tunnels (faces) in orange."],
    ["thumb_arena.png", "Grid size G and deposit distance", "Typical networks in three grids of growing size."],
    ["thumb_turning.png", "Turning, passing and chambers","Sketch of a termite turning, and two termites passing."],
  ];
  const cw = 3.64, gx = (11.53 - 3 * cw) / 2, ih = cw / 2.35, rows = [1.45, 4.05];
  topics.forEach(([img, label, alt], k) => {
    const x = 0.9 + (k % 3) * (cw + gx), y = rows[Math.floor(k / 3)];
    framed(s, img, x, y, cw, ih, alt);
    badge(s, String(k + 1), x, y + ih + 0.14);
    s.addText(label, { x: x + 0.62, y: y + ih + 0.17, w: cw - 0.62, h: 0.7, fontSize: 18, color: C.text1,
                       valign: "top", margin: 0, isTextBox: true });
  });
  s.addText("Then the summary, the limitations of the model and further work",
    { x: 0.9, y: 6.5, w: 11.53, h: 0.35, fontSize: 16, color: "595959", margin: 0, isTextBox: true });
}

// 1 Dig time: pictures only
{
  const s = slide("Slow digging gives far more connected tunnels",
    "G = 100, N = 9, paper's parameter values. Pictures: a typical run (dug cells closest to the median of 100 seeds)",
    "Same termites and rules, only the time to dig one cell differs. We expected dig time not to matter much, yet it " +
    "is one of the strongest parameters: slow digging gives a much more connected network, with more tunnels and more " +
    "chambers. Surprising, since faster digging should get more done; the runs stop when the first tunnel reaches the " +
    "edge, not after a fixed time. Means over 100 seeds: 207 against 597 cells and 3.8 against 18.2 faces. Brown is soil, " +
    "cream is tunnel and nest.");
  kicker(s, "4. Results: dig time");
  heading(s, "Fast digging (T = 1)", 2.02, 1.76, 4.25, "center");
  heading(s, "Slow digging (T = 1000)", 7.07, 1.76, 4.25, "center");
  s.addImage({ path: fig("tunnels_big_dig1.png"), x: 2.02, y: 2.16, w: 4.25, h: 4.25,
               altText: "Final tunnels in a typical run with fast digging (T = 1): a few long tunnels from the nest." });
  s.addImage({ path: fig("tunnels_big_dig1000.png"), x: 7.07, y: 2.16, w: 4.25, h: 4.25,
               altText: "Final tunnels in a typical run with slow digging (T = 1000): a dense branching network." });
}

// 2 Simplest setting: two trapped termites
{
  const s = slide("Two trapped termites fork when digging is slow",
    "Our model, G = 41, N = 2, paper's turning and deposit distance, runs stop at 16 cells dug. 1,000 seeds per T; " +
    "animations: one seed, picked for its clear branches",
    "To narrow down the effect, we shut two termites in one straight dead-end tunnel cut into solid soil: red at the " +
    "tunnel end, blue three cells behind it, both facing the end, and ran the unchanged model rules. Termites always " +
    "pass when they meet here (P = 1), so a meeting can never start a fork: every fork comes from a busy tunnel end. " +
    "Each run stops when 16 cells are dug. With slow digging (T = 1000) all 1,000 runs fork beside a busy end, a " +
    "median of 6 times (middle half 5 to 8). With fast digging (T = 1) the end is free again after one step, so 767 " +
    "of 1,000 runs never fork. The animations show one seed, the same termites and start for both, picked from the " +
    "1,000 because its branching is the clearest: a clear example, not a typical one. With more termites the forks " +
    "grow into branches, as in the colony pictures.");
  kicker(s, "4. Results: simplest setting");
  textBox(s, [["N = 2 termites, one dead-end tunnel, always pass on encounters (P = 1)", "dot"]], 0.9, 1.55, 11.53, 0.58);
  heading(s, "Fast digging (T = 1)", 2.3, 2.2, 4.07, "center");
  heading(s, "Slow digging (T = 1000)", 6.96, 2.2, 4.07, "center");
  s.addImage({ path: fig(STILL ? "trap_dig1_end_crop.png" : "trap_dig1_crop.gif"), x: 2.3, y: 2.58, w: 4.07, h: 3.11,
               altText: "Animation, fast digging: two termites, red and blue, in one dead-end tunnel. The end is free " +
                        "again after one step, so they dig one long winding tunnel, 16 cells, without a fork." });
  s.addImage({ path: fig(STILL ? "trap_dig1000_end_crop.png" : "trap_dig1000_crop.gif"), x: 6.96, y: 2.58, w: 4.07,
               h: 3.11, altText: "Animation, slow digging: one termite digs the tunnel end, the other arrives, finds " +
                                 "the end busy and digs the cell beside it. The tunnel ends in a tree of three branches." });
  textBox(s, [["Slow digging \t(T = 1000): \t100% of runs fork", "arrow"],
              ["Fast digging \t(T = 1): \t\t23% of runs fork", "arrow"]], 2.3, 5.85, 6.67, 0.95);
}

// 3 Digs beside busy ends: the diagram
{
  const s = slide("They fork because the tunnel end is still busy", "Schematic of the model rule",
    "A termite digging the end of a tunnel keeps that cell busy for the whole dig time. The busy cell is neither " +
    "tunnel nor soil, so a second termite that reaches the end finds nothing open ahead and digs into the soil " +
    "beside it. When both are done, the tunnel has forked. With fast digging the end is free again after one step.");
  kicker(s, "4. Results: digs beside busy ends");
  s.addImage({ path: fig("talk_mechanism.png"), x: 0.9, y: 1.85, w: 11.53, h: 11.53 * 3.6 / 11.0,
               altText: "Four steps, soil grains as circles: A digs the grain at the tunnel end; B reaches the end and " +
                        "nothing ahead is open; B digs the grain beside the busy one; both are dug out and the " +
                        "tunnel has forked." });
}

// 4 Digs beside busy ends: the steps and how often
{
  const s = slide("Digs beside busy ends give forks and chambers",
    "G = 100, N = 9, paper's parameter values, 100 seeds per T. " + MEAN,
    "Digging takes long, so the end stays busy; a termite arriving there can only dig beside it. That makes wider " +
    "fronts, and both the extra forks and the extra chambers come from it: they are two symptoms of the same rule. " +
    "The share of all digs that start beside a busy end rises from 0.3% at T = 1 to 24% at T = 1000 (means), steadily, " +
    "with no sudden switch.");
  kicker(s, "4. Results: digs beside busy ends");
  textBox(s, [["1.  Digging one cell takes a long time", "none"], ["2.  The cell at the tunnel end stays busy", "none"],
              ["3.  Termites arriving behind cannot go on", "none"], ["4.  They dig into the soil beside it", "none"],
              ["", "none"], ["More forks and chambers", "arrow"]], 0.9, 1.55, 6.3, 3.0);
  s.addImage({ path: fig("talk_busy_end.png"), x: 7.43, y: 1.55, w: 4.87, h: 4.37,
               altText: "Share of digs that start beside a busy tunnel end against dig time T, from 0.1% at T = 1 to " +
                        "24% at T = 1000." });
}

// 5 Knockout test (optional)
{
  const s = slide("Knockout test: no forks at busy ends, no faces*",
    "G = 100, N = 9, P = 1, T = 1000. Animation: one typical run, same seed with and without",
    "Optional, can go to the backup if time is short. With the switch off, a termite that finds the tunnel end busy " +
    "turns back instead of digging beside it. At P = 1 termites always pass when they meet, so the busy end is the " +
    "only place a tunnel can fork. Same run, same seed, with and without the switch: 550 cells and 14 faces as it " +
    "is, 163 cells and 0 faces switched off (medians of 100 seeds: 540 against 147 cells, 14 against 0 faces). At " +
    "the paper's P = 0.9 the blocked termites branch another way, after meetings, so the faces barely change " +
    "(18 to 16).");
  kicker(s, "4. Results: knockout test");
  textBox(s, [["No digging at busy ends, always pass on encounters (P = 1), slow digging (T = 1000)", "dot"]],
          0.9, 1.55, 11.53, 1.0);
  s.addImage({ path: fig(STILL ? "knockout_animation_end.png" : "knockout_animation.gif"), x: (13.33 - 6.45) / 2,
               y: 2.35, w: 6.45, h: 6.45 * 834 / 1250, altText: "Animation, P = 1, T = 1000, same seed: as it is the termites build a " +
                                         "branching network with 14 faces; with digging beside busy ends switched " +
                                         "off they dig a few long tunnels with 0 faces." });
}

// 6 Chambers
{
  const s = slide("Slow digging also makes more chambers",
    "G = 100, N = 9, paper's parameter values, 100 seeds per T. " + MEAN,
    "Our pipeline thins the tunnels to lines, turns them into a graph and merges the nodes inside each chamber, an " +
    "area at least 3 cells wide. Chambers rise from 4.2 at T = 1 to 16.4 at T = 1000 (means of 100 seeds), 3.9 times, the same " +
    "rise as the digs beside busy ends: a termite digging beside a busy end widens the tunnel.");
  kicker(s, "4. Results: chambers");
  textBox(s, [["Chamber: an area at least 3 cells wide", "dot"], ["4 times the chambers", "arrow"]],
          0.9, 1.55, 6.3, 1.5);
  s.addImage({ path: fig("talk_chambers.png"), x: 7.43, y: 1.55, w: 4.87, h: 4.37,
               altText: "Number of chambers against dig time T, from 4 at T = 1 to 16 at T = 1000." });
}

// 7 Junctions (optional)
{
  const s = slide("Slow digging turns dead ends into junctions*",
    "G = 100, N = 9, others at the paper's values, 100 runs (seeds) per speed, nest left out. Left: error bar = 1 " +
    "standard deviation between runs. Right: each run counted once",
    "Optional. Each fork beside a busy tunnel end adds a three-way junction, so this is the same rule seen node by " +
    "node. A node's degree is the number of edges, here tunnels, that meet there. Dead ends fall from 53% to 32% of " +
    "nodes, three-way junctions rise from 35% to 49% (means of 100 runs, nest left out). When the graph is cleaned " +
    "up, nodes with 2 edges are removed unless they are chamber nodes, so the few nodes left with degree 2 are " +
    "chamber nodes. Right: each run's highest degree other than the nest, typically 4 with fast digging and 5 with " +
    "slow, at most 7 and 11.");
  kicker(s, "4. Results: junctions");
  s.addImage({ path: fig("talk_degree.png"), x: 0.9, y: 1.9, w: 11.53, h: 11.53 * 3.9 / 11.4,
               altText: "Share of nodes with each degree from 1 to 11, fast against slow digging: dead ends fall from " +
                        "53% to 32%, three-way junctions rise from 35% to 49%. Right: the highest degree in each run " +
                        "peaks at 4 with fast digging and 5 with slow." });
}

// 8 Meshedness
{
  const s = slide("Slow digging nearly doubles the meshedness",
    "G = 100, N = 9, paper's parameter values, 100 seeds per T. " + MEAN + ". Pictures: the typical runs",
    "Meshedness is the number of faces divided by the most a flat network with that many nodes could have " +
    "(2 x nodes - 5), as in Buhl et al. 2004. From T = 1 to 1000 (means of 100 seeds): faces 3.8 to 18.2 (4.8 " +
    "times), nodes 22.4 to 59.5 (2.7 times), meshedness 0.087 to 0.161 (1.8 times). A face is a soil pillar enclosed by tunnels, orange in the pictures; " +
    "pillars of 1 or 2 cells are not counted (the pipeline treats them as open, so the pictures show them as tunnel).");
  kicker(s, "4. Results: meshedness");
  textBox(s, [["5 times the faces", "dot"], ["3 times the nodes", "dot"], ["Meshedness nearly doubles", "arrow"]],
          0.9, 1.55, 6.3, 1.6);
  const pw = 5.9, ph = pw / 2.35;
  framed(s, "thumb_faces.png", 0.9, 5.92 - ph, pw, ph, "Middle of the typical fast and slow run, faces in orange.");
  s.addText("Faces (orange): soil enclosed by tunnels. Left fast, right slow", { x: 0.9, y: 5.92 + 0.08, w: pw,
    h: 0.3, fontSize: 14, color: "595959", align: "center", margin: 0, isTextBox: true });
  s.addImage({ path: fig("talk_meshedness.png"), x: 7.43, y: 1.55, w: 4.87, h: 4.37,
               altText: "Meshedness against dig time T, from 0.085 at T = 1 to 0.157 at T = 1000." });
}

// 9 Grid size (optional)
{
  const s = slide("Slow digging stays more meshed in bigger grids*",
    "Pictures: typical slow runs (T = 1000, N = 9, paper's values; dug cells closest to the median of 100 seeds), " +
    "drawn to one scale. Chart: 9 grid sizes, 100 seeds each. " + MEAN,
    "Optional. Each run stops when the first tunnel reaches the edge, so in a bigger grid the termites dig further: " +
    "tripling G triples the median cells dug (601 to 1,825 slow, 196 to 634 fast). Meshedness rises a little with G, " +
    "0.161 to 0.187 slow and 0.087 to 0.121 fast (means), and slow digging stays 1.6 to 1.9 times as meshed as fast at all 9 " +
    "sizes (Mann-Whitney, p below 0.01 at each).");
  kicker(s, "4. Results: meshedness");
  textBox(s, [["Effect mostly independent of grid size G", "arrow"]], 0.9, 1.55, 6.0, 1.0);
  s.addImage({ path: fig("talk_arena_pictures.png"), x: 0.9, y: 1.55 + 5.82 * 4.2 / 5.8 - 5.83 * 4.35 / 8.5, w: 5.83,
               h: 5.83 * 4.35 / 8.5,
               altText: "The typical slow-digging network for G = 100, 200 and 300, drawn to one scale." });
  s.addImage({ path: fig("talk_arena_meshedness.png"), x: 7.18, y: 1.55, w: 5.82, h: 5.82 * 4.2 / 5.8,
               altText: "Meshedness against grid size G from 100 to 300: slow digging 0.157 to 0.186, fast 0.085 to " +
                        "0.120; slow stays well above fast at every size." });
}

// 10 Midpoint
{
  const s = slide("With 9 termites, meshedness rises at dig time 40",
    "N = 9, paper's values. Grid sizes: 47 values of T, 300 seeds each. Deposit distance (G = 100): 24 values of T, " +
    "200 seeds each. Point = fitted midpoint, line = 90% bootstrap range",
    "For each setting we fit an S-curve in log T to the median meshedness: flat at the fast level, rising, flat at " +
    "the slow level. The midpoint is the T halfway up. G = 100, 200, 300 give 51, 40 and 46; D = 10, 15, 30, 60, 100 " +
    "give 39, 37, 48, 41 and 34. Neither goes up or down steadily, so busy tunnel ends start to matter at about the " +
    "same T, around 40 steps per cell. The two sweeps vary one factor at a time.");
  kicker(s, "4. Results: meshedness");
  textBox(s, [["Midpoint: the dig time where meshedness is halfway from its fast to its slow level", "dot"],
              ["Mostly independent of other parameters", "arrow"]], 0.9, 1.55, 11.53, 1.45);
  s.addImage({ path: fig("talk_midpoint.png"), x: 0.9, y: 3.2, w: 11.53, h: 11.53 * 3.2 / 11.0,
               altText: "Fitted midpoint of the meshedness rise for grid sizes 100, 200 and 300 and deposit " +
                        "distances 10 to 100: all between 34 and 51, no trend." });
}

// 11 Meshedness against the other parameters
{
  const s = slide("More turning and less passing raise meshedness",
    "G = 100, slow digging (T = 1000), N = 9, others at the paper's values. " + MEAN + " (100 seeds)",
    "The three panels vary passing chance P, share of moves going straight and deposit distance D, slow digging. " +
    "Means of 100 seeds: meshedness rises from 0.136 to 0.185 as P falls from 1 to 0.5, and from 0.124 to 0.179 as " +
    "the share going straight falls from 82% to 31%. D has little effect: 0.152 to 0.162. Bold ticks mark the paper's values. " +
    "Mann-Whitney p below 0.01 for passing and turning. Faces give the same order.");
  kicker(s, "4. Results: meshedness");
  textBox(s, [["Less passing increases meshedness", "dot"], ["More turning increases meshedness", "dot"],
              ["Deposit distance has little effect", "dot"]], 0.9, 1.55, 11.53, 1.45);
  s.addImage({ path: fig("talk_tuning_meshedness.png"), x: (13.33 - 10.2) / 2, y: 3.3, w: 10.2, h: 10.2 * 3.4 / 11.0,
               altText: "Meshedness against passing chance P, share of moves going straight and deposit distance D: " +
                        "less passing and more turning raise it, D has little effect." });
}

// 11b Chamber number against the other parameters
{
  const s = slide("More turning and less passing add chambers",
    "G = 100, slow digging (T = 1000), N = 9, others at the paper's values. " + MEAN + " (100 seeds). Chamber: " +
    "area at least 3 cells wide, nest included",
    "The three panels vary passing chance P, share of moves going straight and deposit distance D, slow digging. " +
    "Means of 100 seeds: chambers rise from 11.5 to 19.3 as P falls from 1 to 0.5, and from 10.7 to 24.5 as the " +
    "share going straight falls from 82% to 31%. D: 14.0 at D = 10 to 16.7 at D = 100, most of it below the " +
    "paper's 30. Mann-Whitney p below 0.01 for all three (lowest against highest value). Only chambers that hold a " +
    "node of the tunnel graph are counted.");
  kicker(s, "4. Results: number of chambers");
  textBox(s, [["Less passing gives more chambers", "dot"], ["More turning gives more chambers", "dot"],
              ["Deposit distance has a small effect", "dot"]], 0.9, 1.55, 11.53, 1.45);
  s.addImage({ path: fig("talk_chamber_count_tuning.png"), x: (13.33 - 10.2) / 2, y: 3.3, w: 10.2,
               h: 10.2 * 3.4 / 11.0,
               altText: "Number of chambers against passing chance P, share of moves going straight and deposit " +
                        "distance D: from 11.5 to 19.3 as P drops, from 10.7 to 24.5 with more turning, 14.0 to 16.7 with D." });
}

// 12 Chamber sizes
{
  const s = slide("Passing less makes the nest bigger",
    "G = 100, slow digging (T = 1000), N = 9, others at the paper's values. " + MEAN + " (100 seeds). Chamber: " +
    "area at least 3 cells wide, nest included",
    "Mean chamber area = total chamber area / number of chambers. Means of 100 seeds: from P = 1 to 0.5 the mean " +
    "area goes from 7.4 to 13.2 cells and the total from 81 to 237: the nest grows from 58 to 168 cells and the " +
    "tunnels leaving it from 4.4 to 14.6 (its degree). More turning gives 10.7 to 24.5 chambers, but small ones, so " +
    "the mean area drops from 9.1 to 6.7. D changes " +
    "little. The same order holds at all 9 grid sizes.");
  kicker(s, "4. Results: chamber sizes");
  textBox(s, [["Less passing enlarges chambers", "dot"], ["Growth mostly in the nest: area 58 to 168, degree 4 to 15", "sub"],
              ["More turning adds small chambers (11 to 25)", "dot"], ["On average smaller chambers", "sub"],
              ["Deposit distance has little effect", "dot"]], 0.9, 1.55, 11.53, 2.1, 4);
  s.addImage({ path: fig("talk_chamber_tuning.png"), x: (13.33 - 10.2) / 2, y: 3.72, w: 10.2, h: 10.2 * 3.4 / 11.0,
               altText: "Mean chamber area against passing chance P, share going straight and deposit distance D: " +
                        "it rises from 7 to 12 cells as P drops, falls slightly with more turning, flat with D." });
}

// Summary
{
  const s = slide("Summary", "",
    "Start with the bold line: it is the answer of this part. The cards give why, what else changes, and how far it " +
    "holds. Means for N = 9, G = 100: busy-end digs 0.3% to 24% from T = 1 to 1000, faces 3.8 to 18.2, nodes 22.4 " +
    "to 59.5, chambers 4.2 to 16.4, meshedness 0.087 to 0.161. Knockout at P = 1: 0 faces (median). Meshedness x1.4 " +
    "from more turning, x1.4 from less passing. Mean chamber area 7.4 to 13.2 cells from P = 1 to 0.5, mostly the nest.");
  s.addText("The slower termites dig, the more meshed their tunnels become",
    { x: 0.9, y: 1.4, w: 7.5, h: 1.9, fontSize: 32, bold: true, color: C.text1, valign: "middle", margin: 0,
      isTextBox: true });
  const p = 1.6, px = 12.43 - 2 * p - 0.3;
  [[1, "Fast digging"], [1000, "Slow digging"]].forEach(([dig, label], k) => {
    const x = px + k * (p + 0.3);
    framed(s, `thumb_square_dig${dig}.png`, x, 1.4, p, p, `Middle of the typical ${label.toLowerCase()} run.`);
    s.addText(label, { x, y: 1.4 + p + 0.05, w: p, h: 0.3, fontSize: 14, color: "595959", align: "center",
                       margin: 0, isTextBox: true });
  });
  const cards = [
    ["Why", ["A busy end makes the next termite dig beside it", "More forks and more chambers",
             "Without those digs, no faces form"]],
    ["In the network", ["More chambers", "Dead ends turn into junctions", "Faces grow faster than nodes"]],
    ["Grid size and deposit distance", ["Slow digging stays more meshed for every grid size",
                                        "Neither moves the midpoint"]],
    ["Turning and passing", ["Turning more and passing less also raise meshedness",
                             "Less passing enlarges chambers, mostly the nest"]],
  ];
  const cw = (11.53 - 3 * 0.25) / 4, cy = 3.7, ch = 3.05;
  cards.forEach(([head, items], k) => {
    const x = 0.9 + k * (cw + 0.25);
    card(s, x, cy, cw, ch);
    s.addText(head, { x: x + 0.2, y: cy + 0.18, w: cw - 0.4, h: 0.65, fontSize: 18, bold: true, color: C.accent1,
                      valign: "top", margin: 0, isTextBox: true });
    s.addText(bullets(items).map((b) => ({ text: b.text, options: { ...b.options, fontSize: 16 } })),
      { x: x + 0.2, y: cy + 0.85, w: cw - 0.4, h: ch - 1.0, color: C.text1, paraSpaceAfter: 6, valign: "top",
        margin: 0, isTextBox: true });
  });
}

// Limitations
{
  const s = slide("Limitations", "https://doi.org/10.1016/j.ecoinf.2018.02.003",
    "Not on the slide, in case of questions: against the paper's Fig. 5 (our default T = 960, G = 100) our model digs " +
    "204 / 342 / 478 / 599 cells for N = 3 / 5 / 7 / 9, against about 361 / 574 / 850 / 1,050 to 1,250 read from " +
    "the figure. The network numbers also depend on the pipeline's settings (chambers 3 cells wide), which we did " +
    "not vary.");
  const items = [
    ["thumb_turning.png", "One rule at a time",
     "Passing, turning and deposit distance were changed one at a time, so we see no interactions",
     "A termite choosing to go straight or turn, and two termites passing each other."],
    ["thumb_slow.png", "No data from real nests",
     "We can compare with real nests only qualitatively, not calibrate or validate", "A model colony's tunnels."],
  ];
  const cw = (11.53 - 0.4) / 2, cy = 1.45, ch = 5.3, pw = cw - 0.5;
  items.forEach(([img, head, text, alt], k) => {
    const x = 0.9 + k * (cw + 0.4);
    card(s, x, cy, cw, ch);
    framed(s, img, x + 0.25, cy + 0.25, pw, pw / 2.35, alt);
    badge(s, String(k + 1), x + 0.25, cy + 0.45 + pw / 2.35);
    s.addText(head, { x: x + 0.87, y: cy + 0.45 + pw / 2.35, w: pw - 0.62, h: 0.46, fontSize: 24, bold: true,
                      color: C.text1, valign: "middle", margin: 0, isTextBox: true });
    s.addText(text, { x: x + 0.25, y: cy + 1.1 + pw / 2.35, w: pw, h: 1.3, fontSize: 20, color: C.text1,
                      valign: "top", margin: 0, isTextBox: true });
  });
}

// Further work
{
  const s = slide("Further work", "https://doi.org/10.1007/s00265-004-0906-2",
    "1: passing, turning and deposit distance were changed one at a time (limitation 1). 2: our model, like " +
    "Seo et al. 2018, has no pheromones. Buhl et al. 2005, which we implemented first, has a digging pheromone " +
    "that recruits other diggers and a trail pheromone, laid by ants carrying sand, that guides walking. 3: the " +
    "model digs in a flat 100 x 100 grid, real nests are three-dimensional.");
  const items = [
    ["thumb_turning.png", "All rules together",
     "Vary passing, turning and deposit distance together to find interactions",
     "A termite choosing to go straight or turn, and two termites passing each other."],
    ["thumb_pheromone.png", "Pheromones",
     "Add a digging pheromone that recruits diggers and a trail pheromone that guides walking",
     "A digging termite's pheromone drawing a second digger, and a termite carrying a grain laying a trail."],
    ["thumb_3d.png", "3D instead of 2D",
     "Dig in a block of soil instead of a flat grid, like real nests",
     "A flat grid with tunnels, and a block of soil with tunnels going down."],
  ];
  const gap = 0.3, cw = (11.53 - 2 * gap) / 3, cy = 1.45, pw = cw - 0.5, ph = pw / 2.35, ch = 4.55;
  items.forEach(([img, head, text, alt], k) => {
    const x = 0.9 + k * (cw + gap);
    card(s, x, cy, cw, ch);
    framed(s, img, x + 0.25, cy + 0.25, pw, ph, alt);
    badge(s, String(k + 1), x + 0.25, cy + 0.45 + ph);
    s.addText(head, { x: x + 0.87, y: cy + 0.45 + ph, w: pw - 0.62, h: 0.46, fontSize: 22, bold: true,
                      color: C.text1, valign: "middle", margin: 0, isTextBox: true });
    s.addText(text, { x: x + 0.25, y: cy + 1.1 + ph, w: pw, h: 1.6, fontSize: 20, color: C.text1,
                      valign: "top", margin: 0, isTextBox: true });
  });
}

// Backup divider
{
  const s = pres.addSlide({ masterName: "Title" });
  s.addText("Results we had no time for", { placeholder: "title" });
  s.addText("Extra slides for questions", { placeholder: "subtitle" });
  s.addNotes("The talk ends with further work; the slides after this one are for questions.");
}

// 19 Backup: routes through the busiest node
{
  const s = slide("More faces let shortest paths avoid the nest",
    "G = 100, N = 9, others at the paper's values. Pictures: the typical runs, A and B picked by us. " +
    "Chart: 100 seeds per T. " + MEAN,
    "Backup for questions about centrality. A geodesic is the shortest path along the tunnels between two nodes, " +
    "measured in cells (network lecture). The share of the geodesics between other pairs of nodes that pass " +
    "through a node is its betweenness, normalised; the chart shows the highest value in each run, the maximum " +
    "betweenness. That busiest node is the nest in 76% of runs with " +
    "fast digging and 70% with slow, and the nest's own betweenness is almost the same (0.68 and 0.53). Faces give other " +
    "ways round, so with slow digging the geodesics spread over more junctions; in the typical slow run a small chamber " +
    "18 cells from the nest is on 40% of geodesics, the nest on 34%. Slow digging never raises the maximum " +
    "betweenness, in all 39 settings of the sweep at this grid size (13 parameter sets x 3 values of N). With always " +
    "passing and fast digging the network is a pure star (maximum betweenness 1). A bigger arena lowers it a little " +
    "(0.69 to 0.60 fast, 0.54 to 0.47 slow, 100 to 300 cells wide). The example: in the typical fast run every pair of " +
    "nodes on opposite sides of the nest (13 pairs, at least 120 degrees apart, 12 to 35 cells out) has its shortest " +
    "path through the nest; in the typical slow run 130 of 297 such pairs go round it. A and B are one pair from " +
    "each, picked for a clear picture. Slow digging means a long dig time: faces go from 3 at dig time 1 to 18 at " +
    "dig time 1000.");
  s.addText(bullets([
    "Betweenness: the share of geodesics (shortest paths) that pass through a node",
    "Maximum betweenness: 0.69 with fast digging (usually the nest), 0.54 with slow",
    "Slow digging (long dig time) makes more faces, 4 to 18: a second way round the nest",
  ]), { ...BODY, h: 1.5 });
  const h = 3.8, w = h * 10.4 / 3.8;
  s.addImage({ path: fig("talk_routes.png"), x: (13.33 - w) / 2, y: 3.05, w, h,
               altText: "Left: in the typical fast run the shortest path from A to B, on opposite sides of the nest, " +
                        "goes through the nest. Middle: in the typical slow run the shortest path from A to B goes " +
                        "round a face, past the nest. Right: in all 100 runs the maximum betweenness falls from 0.69 at " +
                        "dig time 1 to 0.54 at dig time 1000." });
}

// 20 Backup: the other network measures
{
  const s = slide("Closeness and clustering add little new",
    "G = 100, N = 9, others at the paper's values. Medians of 100 seeds at T = 1 (fast) and T = 1000 (slow)",
    "Backup for questions about other measures from network science, computed on the same graphs. Degree " +
    "assortativity compares the degree at the two ends of every tunnel: below 0, nodes with many " +
    "tunnels connect to dead ends (a star); above 0, to other busy junctions. It rises from -0.23 to +0.04 in all " +
    "39 settings at this grid size; with always passing and fast digging the network is a pure star (-1). With fast " +
    "digging 2 of the nest's 7 tunnels end blind (median), with slow digging none of its 8. Closeness is 1 / the " +
    "mean tunnel distance from a node to all the others: 0.025 to 0.019, so mean distances of 40 to 54 cells. It follows " +
    "network size (correlation 0.72 with log cells dug, 196 to 601 cells). Clustering is the share of a node's " +
    "neighbour pairs that are joined directly, closing a triangle; flat tunnel networks rarely make triangles.");
  const head = { bold: true, fill: { color: "F2F2F2" } };
  const rows = [
    ["Measure", "In tunnel terms", "Fast to slow digging", "What it shows"].map((t) => ({ text: t, options: head })),
    ["Closeness", "1 / mean tunnel distance from a node to all the others", "0.025 to 0.019 (40 to 54 cells)",
     "Falls as the network grows (3 times the cells)"],
    ["Clustering", "Share of a node's neighbours that are joined directly (triangles)", "0.05 to 0.08",
     "Flat tunnels rarely close triangles"],
    ["Degree assortativity", "Do nodes with many tunnels link to busy junctions (above 0) or to dead ends " +
     "(below 0)?", "-0.23 to +0.04", "Fast: 2 of the nest's 7 tunnels end blind; slow: none of 8"],
  ];
  s.addTable(rows, { x: 0.9, y: 1.7, w: 11.53, colW: [2.3, 4.1, 2.0, 3.13], fontSize: 17, color: C.text1,
                     valign: "middle", margin: 0.1, border: { type: "solid", pt: 0.75, color: "D9D9D9" } });
}

(async () => {
  // pptxgenjs also writes folder entries into the zip, which some cloud viewers refuse: copy the files only
  const JSZip = require(require.resolve("jszip", { paths: [path.dirname(require.resolve("pptxgenjs"))] }));
  const zip = await JSZip.loadAsync(await pres.write({ outputType: "nodebuffer" }));
  const clean = new JSZip();
  for (const [name, entry] of Object.entries(zip.files)) {
    if (!entry.dir) clean.file(name, await entry.async("nodebuffer"), { createFolders: false });
  }
  fs.writeFileSync(OUT, await clean.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log("wrote " + OUT);
})();
