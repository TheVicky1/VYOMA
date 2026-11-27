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
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle


def build(root, evidence, output, linux=None):
    def read(relative):
        return json.loads((root / relative).read_text())

    manifest = read("artifacts/manifest.json")
    report = read("reports/science/c3a_val_benchmark.json")
    shocks = read("reports/science/c3a_shock_benchmark.json")
    if report["checkpoint_hash"] != manifest["model_hash"] or shocks["checkpoint_hash"] != manifest["model_hash"]:
        raise ValueError("Scientific reports must match the submitted checkpoint")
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

    para("VYOMA", "BriefTitle")
    para(
        "<b>India's monsoon, with a what-if.</b> | Track 2 submission<br/>Harshita Gupta and Vicky | github.com/TheVicky1/DevForge",
        "BriefSmall",
    )
    para(
        "VYOMA is an offline weather simulator for India. It takes three observed days, forecasts the days ahead, then lets a user change a weather condition and compare the result. The same trained model produces both forecasts; the difference shows how that model responds to the change."
    )
    heading("What a user does")
    para(
        "<b>1. Load weather.</b> Use the bundled historical sample or upload compatible data.<br/><b>2. Change a condition.</b> Warm the Bay of Bengal, weaken Arabian Sea winds, or define a custom change.<br/><b>3. Compare the outcome.</b> Click a map region, compare original and changed forecasts, and inspect daily or accumulated rainfall."
    )
    heading("System architecture")
    table(
        [
            ["INTERACTIVE SIMULATOR", "OFFLINE PYTHON BACKEND"],
            [
                "India map, region selection, weather layers and scenario controls",
                "Validate inputs and load bundled model, transforms and static geography",
            ],
            [
                "Send the same observed weather with or without a selected change",
                "Apply the change once to the last observed day, then run the learned daily model",
            ],
            [
                "Display original, scenario and difference maps; calculate regional rainfall",
                "Return daily physical weather fields to the simulator",
            ],
        ],
        [250, 273],
    )
    para(
        "<b>Data flow:</b> three observed days + optional change → input checks → normalisation → daily model → physical weather fields → maps and regional rainfall.",
        "BriefSmall",
    )
    heading("How the forecast works")
    para(
        "The submitted <b>MonsoonResCNN-1.0.0 (C3-A)</b> is a residual convolutional network with 48 hidden channels and four blocks. It uses recent weather, land/sea, terrain height and time of year to predict the next day. That prediction becomes part of the next input, and the model repeats this step for the requested forecast length."
    )
    table(
        [
            ["Input", "Output", "Coverage"],
            ["3 days × 6 weather fields", "1-14 daily forecast steps", "32 × 36 cells, 1° spacing"],
            [
                "Temperature; rainfall; east and north wind; pressure; column moisture",
                "The same six fields, returned in physical units",
                "Cell centres: 6.5-37.5°N, 65.5-100.5°E",
            ],
        ],
        [174, 174, 175],
    )
    para(
        "Units: temperature K; rainfall mm/day; wind m/s; pressure Pa; column moisture kg/m². Forecast cells span roughly 100 km. Detailed satellite imagery helps navigation; it does not add forecast resolution.",
        "BriefSmall",
    )
    heading("What makes a comparison meaningful")
    para(
        "Both runs start from identical weather. Only the chosen input change differs, and it is applied once before forecasting. A zero-change run exactly reproduced the original forecast in all 718 recorded validation windows. Regional rainfall is computed from model outputs, rather than supplied as a fixed scenario result."
    )
    story.append(PageBreak())
    para("VYOMA / EVIDENCE", "BriefTitle")
    heading("Training and forecast quality")
    para(
        "Recorded data split: <b>2005-2017 training; 2018-2019 validation; 2020-2021 sealed test.</b> Normalisation uses training data; rainfall uses a log transform. The checkpoint-matched report contains 718 successful validation windows. The sealed test was not evaluated in this audit."
    )
    rows = [["Weather field", "Day 4 skill*", "Day 8 skill*"]]
    for channel, label in [
        ("t2m", "Temperature"),
        ("tp", "Rainfall"),
        ("u10", "East wind"),
        ("v10", "North wind"),
        ("msl", "Pressure"),
        ("tcwv", "Column moisture"),
    ]:
        rows.append(
            [
                label,
                *[
                    f"{report['per_lead_metrics'][f'day_{day}']['skill_vs_best'][channel] * 100:+.2f}%"
                    for day in (4, 8)
                ],
            ]
        )
    table(rows, [243, 140, 140])
    para(
        "*Reduction in latitude-weighted forecast error against the better of persistence (repeat the last day) and seasonal climatology. Positive is better. Day 4 beats persistence in all six fields; by day 8, temperature, rainfall and moisture fall below the better baseline. Heavy-rain detection CSI (10 mm/day; higher is better): 0.521 on day 1, 0.345 on day 4, 0.307 on day 8.",
        "BriefSmall",
    )
    heading("Does the model respond to weather changes?")
    para(
        "Bay warming adds 3 K to air temperature and 15% to column moisture. Arabian wind weakening reduces winds by 40%. The recorded checks measure whether a response begins near the changed area, spreads outward and stays within the stability threshold."
    )
    rows = [["Change / 718 windows", "Local response", "Spreads outward", "Stable (≤5 std)"]]
    for name, label in [("warm_ocean_bay", "Bay warming"), ("monsoon_stall_arabian", "Arabian winds")]:
        counts = shocks["shock_diagnostics"][name]["pass_counts"]
        rows.append([label, str(counts["localized"]), str(counts["propagates"]), str(counts["stable"])])
    table(rows, [190, 111, 111, 111])
    para(
        "All shock outputs passed physical validity checks. Arabian wind propagation remains weak, and some responses exceed the stability threshold. Mean spatial-variance checks also hide uneven rainfall performance: only 41.9% of rainfall windows meet the specified variance range. These are model limitations, not resolved claims of realistic causality.",
        "BriefSmall",
    )
    heading("Runs without internet or a GPU")
    para(
        '<font name="Courier">python serve.py --port 8000</font><br/><b>POST /health</b> confirms model readiness. <b>POST /simulate</b> accepts physical weather arrays, seasonal phase, forecast length and an optional change; it returns daily weather arrays and inference time. Weights, transforms and static fields are in the repository. No runtime download or substitute forecast is used.'
    )
    if sandbox:
        timing = sandbox["ten_step_timing"]
        para(
            f"<b>Measured Linux rehearsal:</b> 4 CPUs, 6 GB RAM cap, no GPU or network, read-only repository. Across {timing['samples']} ten-day HTTP calls, the slowest took <b>{timing['max_s']:.3f} s</b>; peak container memory was <b>{int(sandbox['memory_peak_bytes']) / 1024**2:.0f} MiB</b>. This used x86 Linux emulation on Apple Silicon, not judge hardware.",
            "BriefSmall",
        )
    test_summary = re.search(
        r"(\d+) passed, (\d+) skipped[^\n]*?(\d+) subtests passed", (evidence / "tests.log").read_text()
    )
    if not test_summary:
        raise ValueError("Expected actual pytest counts in the acceptance transcript")
    passed, skipped, subtests = test_summary.groups()
    para(
        f"<b>Verification:</b> {passed} tests passed, {skipped} skipped, {subtests} subtests passed. Official API validator passed; repository scanner scored 15/15 with no flags. Browser checks covered real inference, map selection, scenarios, uploads and replay. Hidden requests and the final competition score remain unmeasured.",
        "BriefSmall",
    )
    heading("Scope")
    para(
        "VYOMA supports coarse regional weather comparisons. It does not predict flood depth, dam inflow, crop yield or street-level warnings. Soil and sector indicators are illustrative summaries, not separately trained impact models.",
        "BriefSmall",
    )
    para(
        "Sources: reports/science/c3a_val_benchmark.json; c3a_shock_benchmark.json; reports/platform/track2-guidelines-20261127/. Code: MIT. Map references: NASA Earth Observatory, Natural Earth and Beck et al. (2023), CC BY 4.0, doi:10.1038/s41597-023-02549-6.",
        "BriefSmall",
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 7.2)
        canvas.setFillColor(colors.HexColor("#466477"))
        canvas.drawString(36, 22, "VYOMA | Track 2 submission")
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
            title="VYOMA - Track 2 Submission Brief",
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
