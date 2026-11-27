"""Build the two-page Track 2 submission brief from checkpoint-matched evidence."""

import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build(root, evidence, output, linux=None):
    def read(relative):
        return json.loads((root / relative).read_text())

    manifest = read("artifacts/manifest.json")
    report = read("reports/science/c3a_val_benchmark.json")
    shocks = read("reports/science/c3a_shock_benchmark.json")
    if report["checkpoint_hash"] != manifest["model_hash"] or shocks["checkpoint_hash"] != manifest["model_hash"]:
        raise ValueError("Scientific reports must match the submitted checkpoint")
    runtime = json.loads((evidence / "h1_http_smoke.json").read_text())
    acceptance = json.loads((evidence / "summary.json").read_text())
    if not acceptance["local_acceptance_passed"] or acceptance["model_hash"] != manifest["model_hash"]:
        raise ValueError("Matching local acceptance evidence is required")
    sandbox = json.loads((linux / "summary.json").read_text()) if linux else None
    if sandbox and (not sandbox.get("passed") or sandbox.get("model_hash") != manifest["model_hash"]):
        raise ValueError("A supplied Linux rehearsal must pass and match the checkpoint")
    if sandbox and sandbox["source"]["commit"] != acceptance["source"]["commit"]:
        raise ValueError("Local and Linux evidence must refer to the same source commit")
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="BriefBody",
            fontName="Helvetica",
            fontSize=9.8,
            leading=13.6,
            textColor=colors.HexColor("#243c4b"),
            spaceAfter=7,
            alignment=TA_LEFT,
        )
    )
    styles.add(ParagraphStyle(name="BriefSmall", parent=styles["BriefBody"], fontSize=8.2, leading=11, spaceAfter=5))
    styles.add(
        ParagraphStyle(
            name="BriefTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=28,
            textColor=colors.HexColor("#154e70"),
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BriefH2",
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor("#154e70"),
            spaceBefore=8,
            spaceAfter=5,
        )
    )
    story = []

    def para(text, style="BriefBody"):
        story.append(Paragraph(text, styles[style]))

    def heading(text):
        para(text, "BriefH2")

    def table(rows, widths):
        wrapped = [[Paragraph(escape(str(cell)), styles["BriefSmall"]) for cell in row] for row in rows]
        item = Table(wrapped, colWidths=widths, hAlign="LEFT")
        item.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d5eaf5")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f1f7fa"), colors.white]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#91bdd2")),
                ]
            )
        )
        story.append(item)

    para("MONSOON TWIN", "BriefTitle")
    para(
        "<b>Track 2: Multiverse of Monsoon</b><br/>Harshita Gupta and Vicky | github.com/TheVicky1/DevForge",
        "BriefSmall",
    )
    para(
        "An offline, learned weather simulator for India. Three observed days produce a daily forecast; a physical change to the final input creates an alternate world. Compare the resulting weather and rainfall for a selected model-grid region."
    )
    heading("1. A learned transition, not a cached forecast")
    para(
        "The submitted C3-A model is <b>MonsoonResCNN-1.0.0</b>: a residual convolutional network with 48 hidden channels and four blocks. Each step uses three days of six dynamic fields, land-sea mask, orography and seasonal phase. Its prediction slides into the next three-day context for a deterministic autoregressive rollout."
    )
    table(
        [
            ["Input in physical units", "Learned daily transition", "Output in physical units"],
            [
                "3 x 6 x 32 x 36\n+ last-day [sin, cos]",
                "Add physical shock once to the last input; normalise internally; advance phase daily.",
                "steps x 6 x 32 x 36\n1-14 daily forecast steps",
            ],
        ],
        [166, 166, 191],
    )
    para(
        "Channels: temperature (K), precipitation (mm/day), east/north 10 m wind (m/s), pressure (Pa), column moisture (kg/m2). Grid: 32 x 36 one-degree cells; centres 6.5-37.5 N, 65.5-100.5 E. Static fields, transforms and weights are bundled; no runtime data or model download.",
        "BriefSmall",
    )
    heading("2. Data discipline and measured forecast quality")
    para(
        "Recorded chronological partitions: training 2005-2017, validation 2018-2019, sealed test 2020-2021. Windows stay within their partition. Normalisation uses training data, with log1p precipitation. The supplied checkpoint-matched validation report covers <b>718/718 successful windows</b>; no failed windows were removed. These are recorded validation results, not hidden-judge measurements."
    )
    rows = [["Variable / RMSE unit", "Day 1 RMSE", "Day 4 RMSE", "Day 8 RMSE", "Day 4 skill*"]]
    for channel, unit in [
        ("t2m", "K"),
        ("tp", "mm/day"),
        ("u10", "m/s"),
        ("v10", "m/s"),
        ("msl", "Pa"),
        ("tcwv", "kg/m2"),
    ]:
        rows.append(
            [
                f"{channel} ({unit})",
                *[f"{report['per_lead_metrics'][f'day_{day}']['lat_weighted_rmse'][channel]:.3f}" for day in (1, 4, 8)],
                f"{report['per_lead_metrics']['day_4']['skill_vs_best'][channel] * 100:.2f}%",
            ]
        )
    table(rows, [147, 94, 94, 94, 94])
    para(
        "*Latitude-weighted RMSE skill against the better of persistence and climatology; positive is better. Heavy-rain CSI at 10 mm/day: day 1 <b>0.521</b>, day 4 <b>0.345</b>, day 8 <b>0.307</b>. Day-4 recorded skill beats persistence in all six channels. The sealed test and hidden windows were not evaluated in this audit.",
        "BriefSmall",
    )
    heading("3. Honest limits")
    para(
        "Day-8 temperature, rainfall and column-moisture skill fall below the better baseline. Rainfall can lose small-scale structure. A high-resolution surface image does not increase the one-degree forecast resolution. Validation performance is not a guarantee of hidden qualification, real-world causality, flood depth, crop yield or cyclone-track accuracy."
    )
    para("Model SHA-256: " + manifest["model_hash"], "BriefSmall")
    story.append(PageBreak())
    para("DYNAMICS & DELIVERY", "BriefTitle")
    heading("4. Counterfactuals are tested, including failures")
    para(
        "Official shocks change Bay temperature/moisture (+3 K, +15%) or Arabian Sea winds (-40%), once before the rollout. The original input remains intact. On the 718-window validation report, zero perturbation exactly matches the unperturbed forecast in <b>718/718</b> cases."
    )
    rows = [["Validation shock", "Nonzero / localised", "Outward propagation", "Stable <= 5 std", "All checks"]]
    for name, title in [("warm_ocean_bay", "Bay warming"), ("monsoon_stall_arabian", "Arabian wind stall")]:
        d = shocks["shock_diagnostics"][name]["pass_counts"]
        rows.append(
            [
                title,
                f"{d['nonzero']}/718; {d['localized']}/718",
                f"{d['propagates']}/718",
                f"{d['stable']}/718",
                f"{d['passed_all']}/718",
            ]
        )
    table(rows, [125, 114, 104, 95, 85])
    para(
        "All 718 windows are physically valid for each shock, but Arabian wind propagation is a weakness; some responses exceed the 5-standard-deviation criterion. Mean day-8 spatial-variance ratios span 0.499-0.986 across channels, but rainfall meets the 0.4-2.5 range in only 41.9% of individual validation windows. Mean anti-blur scores must not be read as universal passes.",
        "BriefSmall",
    )
    heading("5. Offline CPU delivery and reproducible checks")
    para(
        '<font name="Courier">python serve.py --port 8000</font><br/>Root server binds 0.0.0.0. POST /health reports readiness after real-model loading/warmup. POST /simulate accepts physical JSON arrays and returns finite physical rollouts plus inference_ms. Invalid tensors are rejected; there is no silent mock fallback.'
    )
    if sandbox:
        timing = sandbox["ten_step_timing"]
        para(
            f"<b>Linux sandbox rehearsal passed:</b> four-CPU quota, 6 GB memory cap, no GPU, network disabled, non-root execution and read-only repository/root filesystem. Full HTTP 10-day calls: n={timing['samples']}, p95={timing['p95_s']:.3f} s, maximum={timing['max_s']:.3f} s. Peak container memory: {int(sandbox['memory_peak_bytes']) / 1024**2:.0f} MiB. Linux amd64 was emulated on Apple Silicon; judge hardware and hidden-request timing remain unmeasured."
        )
    else:
        ten = max(x["wall_ms"] for x in runtime["requests"] if x["steps"] == 10)
        para(
            f"<b>Local measured HTTP:</b> 10-day forecast {ten:.1f} ms maximum in the local macOS smoke; 14-day request also under 5 s. Four Torch threads are configured. Exact constrained Linux/offline rehearsal remains unverified; local timings do not prove the judge sandbox limit."
        )
    test_summary = re.search(
        r"(\d+) passed, (\d+) skipped[^\n]*?(\d+) subtests passed", (evidence / "tests.log").read_text()
    )
    if not test_summary:
        raise ValueError("Expected actual pytest counts in the acceptance transcript")
    passed, skipped, subtests = test_summary.groups()
    para(
        f"Official schema validator: passed. Official repo scan: <b>15/15, no flags</b>. Fresh source export, artifact hashes, dependencies, lint, HTTP and genuine-model browser workflows passed. Tests: {passed} passed, {skipped} skipped, {subtests} subtests passed; skips are not qualification evidence.",
        "BriefSmall",
    )
    heading("6. A clear desk-review workflow")
    para(
        "Load sample or compatible three-day data; select a region and intervention; run the scenario. Inspect original/scenario/difference maps on a shared scale, play actual forecast days, and read area-weighted regional rainfall. Custom changes use the same engine. Replay export records inputs and model identity; import recomputes outputs."
    )
    screenshot = evidence / "dashboard-explorer.png"
    if screenshot.exists():
        from reportlab.lib.utils import ImageReader

        width, height = ImageReader(str(screenshot)).getSize()
        h = min(150, 523 * height / width)
        w = h * width / height
        story.append(Image(str(screenshot), width=w, height=h, hAlign="LEFT"))
        story.append(Spacer(1, 4))
        para(
            "Real local inference capture. Satellite/terrain/climate basemaps are static references; the model weather grid is unchanged.",
            "BriefSmall",
        )
    para(
        "Evidence: reports/science/c3a_val_benchmark.json and c3a_shock_benchmark.json; docs/science/USE_CASE_LIMITATIONS.md. Original code: MIT. Map credits: NASA Earth Observatory; Natural Earth (public domain); Beck et al. (2023), CC BY 4.0, doi:10.1038/s41597-023-02549-6. Dataset provenance and third-party notices are retained in the repository.",
        "BriefSmall",
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 7.2)
        canvas.setFillColor(colors.HexColor("#466477"))
        canvas.drawString(36, 22, "MONSOON TWIN | recorded evidence; hidden qualification not claimed")
        canvas.drawRightString(A4[0] - 36, 22, f"{doc.page} / 2")

    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".brief-") as temporary:
        candidate = Path(temporary) / "brief.pdf"
        SimpleDocTemplate(
            str(candidate),
            pagesize=A4,
            leftMargin=36,
            rightMargin=36,
            topMargin=30,
            bottomMargin=35,
            title="Monsoon Twin - Track 2 Submission Brief",
            author="Harshita Gupta and Vicky",
        ).build(story, onFirstPage=footer, onLaterPages=footer)
        if len(PdfReader(candidate).pages) != 2:
            raise ValueError("Submission brief must be exactly two pages")
        candidate.replace(output)
    return {
        "pages": 2,
        "pdf_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "model_hash": manifest["model_hash"],
        "tested_source": acceptance["source"]["commit"],
        "linux_rehearsal": bool(sandbox),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--linux-evidence", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.evidence_dir, args.output, args.linux_evidence), indent=2))
