import {
	readFileSync as read,
	writeFileSync as write,
	mkdirSync,
	readdirSync,
} from "node:fs";
import { resolve, join } from "node:path";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
process.chdir(import.meta.dirname);
const out = "docs/images",
	file = (_, n) => n,
	data = (_, n) => read(n, "utf8").replace(/^\uFEFF/, "");
const csv = (i, n) => {
	const [h, ...rows] = data(i, n).trim().split(/\r?\n/);
	const keys = h.split(",");
	return rows.map((r) =>
		Object.fromEntries(r.split(",").map((v, j) => [keys[j], v])),
	);
};
const col = (a, k) => a.map((x) => +x[k]),
	sum = (a, k) => col(a, k).reduce((s, x) => s + x, 0),
	min = (a, k) => Math.min(...col(a, k)),
	max = (a, k) => Math.max(...col(a, k));
const fmt = (x, d = 2) => Number(x).toFixed(d),
	f = (x) => +fmt(x),
	esc = (x) =>
		String(x)
			.replaceAll("&", "&amp;")
			.replaceAll("<", "&lt;")
			.replaceAll(">", "&gt;");
const navy = "#102a45",
	ink = "#183650",
	muted = "#475f76",
	teal = "#007866",
	blue = "#225bca",
	orange = "#bc430d",
	grid = "#d7e2ec",
	bg = "#f6f9fc",
	pale = "#e1f4ef",
	sand = "#fff0df",
	white = "#fff";
const rect = (x, y, w, h, c, r = 0) =>
	'<rect x="' +
	f(x) +
	'" y="' +
	f(y) +
	'" width="' +
	f(w) +
	'" height="' +
	f(h) +
	'" rx="' +
	r +
	'" fill="' +
	c +
	'"/>';
const txt = (x, y, s, size = 20, c = ink, w = 500, a = "start") =>
	'<text x="' +
	f(x) +
	'" y="' +
	f(y) +
	'" text-anchor="' +
	a +
	'" fill="' +
	c +
	'" font-size="' +
	size +
	'" font-weight="' +
	w +
	'">' +
	esc(s) +
	"</text>";
const mid = (x, y, s, size = 20, c = ink, w = 600) =>
	txt(x, y, s, size, c, w, "middle");
const line = (x, y, u, v, c = grid, w = 1, d = "") =>
	'<path stroke="' +
	c +
	'" stroke-width="' +
	f(w) +
	'" ' +
	(d ? 'stroke-dasharray="' + d + '"' : "") +
	' d="M' +
	f(x) +
	" " +
	f(y) +
	" L" +
	f(u) +
	" " +
	f(v) +
	'" />';
const dot = (x, y, r, c, stroke = white, w = 2) =>
	'<circle cx="' +
	f(x) +
	'" cy="' +
	f(y) +
	'" r="' +
	r +
	'" fill="' +
	c +
	'" stroke="' +
	stroke +
	'" stroke-width="' +
	w +
	'"/>';
const path = (pts, c, w = 4, d = "") =>
	'<polyline points="' +
	pts.map((p) => p.map(f).join(",")).join(" ") +
	'" fill="none" stroke="' +
	c +
	'" stroke-width="' +
	w +
	'" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="' +
	d +
	'"/>';
const svg = (s, w = 800, h = 480) =>
	'<svg xmlns="http://www.w3.org/2000/svg" width="' +
	w +
	'" height="' +
	h +
	'" viewBox="0 0 ' +
	w +
	" " +
	h +
	'" font-family="Arial, sans-serif">' +
	s +
	"</svg>";
const save = (n, s, h = 480) => write(join(out, n + ".svg"), svg(s, 800, h));
const frame = (title, scope, h = 480) =>
	rect(0, 0, 800, h, bg) +
	txt(30, 42, title, 28, navy, 700) +
	txt(30, 74, scope, 19, muted);
const legend = (x, y, c, s, d = "") =>
	line(x, y - 6, x + 34, y - 6, c, 5, d) + txt(x + 45, y, s, 20, c, 700);
const scale = (a, b, c, d) => (x) => c + ((x - a) * (d - c)) / (b - a);
function gridXY(X, Y, xs, ys, x1 = 92, x2 = 758, yt = 134, yb = 396) {
	return (
		xs
			.map(
				(x) => line(X(x), yt, X(x), yb) + mid(X(x), yb + 28, x, 19, muted, 500),
			)
			.join("") +
		ys
			.map(
				(y) =>
					line(x1, Y(y), x2, Y(y)) +
					txt(x1 - 12, Y(y) + 7, y, 19, muted, 500, "end"),
			)
			.join("")
	);
}
{
	let a = frame(
		"From CSV to a test decision",
		"Schematic illustration   /   Offline Python pipeline   ·   5 V rail",
	);
	const box = (x, y, w, h, t, s, c = navy) =>
		rect(x, y, w, h, c, 10) +
		mid(x + w / 2, y + 35, t, 22, white, 700) +
		mid(x + w / 2, y + 65, s, 19, white, 500);
	a +=
		box(26, 118, 205, 87, "Synthetic data", "120 readings", blue) +
		box(26, 255, 205, 87, "Simulation", "180 samples", teal);
	a +=
		path(
			[
				[231, 162],
				[261, 162],
				[261, 301],
				[231, 301],
			],
			muted,
			3,
		) +
		line(261, 230, 293, 230, muted, 3) +
		path(
			[
				[282, 222],
				[293, 230],
				[282, 238],
			],
			muted,
			3,
		);
	a +=
		rect(295, 118, 239, 224, navy, 10) +
		mid(415, 161, "Screen each row", 22, white) +
		mid(415, 203, "4.850–5.150 V", 23, "#95ecd6") +
		mid(415, 241, "5 mV guard", 21, white) +
		line(312, 264, 518, 264, "#7591a1") +
		mid(415, 306, "Keep both attempts", 20, white);
	for (const [i, s] of ["HTML", "Excel", "JSON"].entries()) {
		const y = 120 + i * 78;
		a +=
			line(534, y + 32, 608, y + 32, muted, 3) +
			path(
				[
					[597, y + 24],
					[608, y + 32],
					[597, y + 40],
				],
				muted,
				3,
			) +
			rect(612, y, 160, 64, "#dfebf8", 10) +
			mid(692, y + 40, s, 22, navy);
	}
	a +=
		rect(26, 382, 746, 73, sand, 10) +
		mid(
			400,
			427,
			"B-1-3   /   ADC sample 3      4.810 V   <   4.850 V      →      FAIL",
			23,
			orange,
			700,
		);
	save("pipeline", a);
}
{
	const pairs = csv(3, "outputs/synthetic/Pairs.csv").filter(
		(p) => p.dut === "A",
	);
	assert.equal(pairs.length, 15);
	assert.ok(pairs.every((r) => Math.abs(r.diff_mV - 12) < 1e-8));
	const Y = scale(-8, 18, 390, 102);
	let a = frame(
		"Perfect correlation can hide an offset",
		"Synthetic data   /   Device A   ·   ADC minus meter (mV)   ·   Five pairs per load",
	);
	a += rect(89, Y(5), 660, Y(-5) - Y(5), pale);
	for (const v of [-5, 0, 5, 12])
		a +=
			line(89, Y(v), 749, Y(v), v === 0 ? muted : grid) +
			txt(71, Y(v) + 7, v, 20, muted, 500, "end");
	for (const [j, p] of pairs.entries())
		a += dot(111 + j * 44, Y(+p.diff_mV), 7, orange);
	for (const [j, t] of ["0.1 A", "0.5 A", "1 A"].entries())
		a +=
			mid(199 + j * 220, 420, t, 21) +
			line(89 + j * 220, 104, 89 + j * 220, 390);
	a +=
		mid(420, 139, "+12 mV in every pair", 22, orange) +
		mid(420, Y(0) - 15, "±5 mV review band", 21, teal) +
		mid(
			420,
			457,
			"Load current   /   Paired readings in sample order",
			19,
			muted,
		);
	save("offset", a);
}
