#!/usr/bin/env python3
"""OptionPulse docs invariant checker. Exit 0 = all pass, 1 = drift detected."""
import re, glob, os, sys

root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
os.chdir(root)

docs_files = sorted(f for f in glob.glob("docs/*.md"))
root_files = [f for f in ["CLAUDE.md"] if os.path.exists(f)]
files = root_files + docs_files

if not docs_files:
    print("docs-sync: no .md files in docs/"); sys.exit(0)

T = {f: open(f, encoding="utf-8").read() for f in files}
fails = []

def need(cond, msg):
    if not cond: fails.append(msg)

# INV-1: version consistent (docs/CHANGELOG.md owns it)
m = re.search(r"\[(\d+\.\d+\.\d+)\]", T.get("docs/CHANGELOG.md", ""))
ver = m.group(1) if m else None
if ver:
    for f in ("docs/README.md", "docs/PROJECT.md", "docs/CONTROLLER.md", "docs/FLOW.md"):
        if f in T: need(ver in T[f], f"INV-1 version {ver} missing in {f}")
else:
    fails.append("INV-1 no version found in docs/CHANGELOG.md")

# INV-2: iteration consistent (docs/CONTROLLER.md owns it)
it = None
mm = re.search(r"(ITER-\d+)", T.get("docs/CONTROLLER.md", ""))
if mm:
    it = mm.group(1)
    for f in ("docs/PROJECT.md", "docs/MEMORY.md", "docs/FLOW.md"):
        if f in T: need(it in T[f], f"INV-2 {it} missing in {f}")

# INV-3: every ADR-NNNN referenced in ARCHITECTURE.md has a section in DECISIONS.md
arch = T.get("docs/ARCHITECTURE.md", "")
dec  = T.get("docs/DECISIONS.md", "")
for m in re.finditer(r"ADR-(\d+)", arch):
    aid = f"ADR-{m.group(1)}"
    need(f"## {aid}" in dec or f"# {aid}" in dec,
         f"INV-3 {aid} referenced in ARCHITECTURE.md but no section in DECISIONS.md")

# INV-4: every PROBLEM_LOG entry has a valid status emoji
valid = {"🔴 Open", "🟡 In-Progress", "🟢 Resolved", "⚫ Won't-Fix"}
prob = T.get("docs/PROBLEM_LOG.md", "")
for m in re.finditer(r"\|\s*(PRB-\d+)\s*\|[^|]+\|[^|]+\|([^|]+)\|", prob):
    pid, cell = m.group(1), m.group(2).strip()
    need(any(s in cell for s in valid), f"INV-4 {pid} has unrecognised status '{cell}'")

# INV-5: resolved problems older than 2 iterations digested into MEMORY.md
mem = T.get("docs/MEMORY.md", "")
cur_m = re.search(r"ITER-(\d+)", T.get("docs/CONTROLLER.md", ""))
cur_i = int(cur_m.group(1)) if cur_m else 0
for m in re.finditer(r"\|\s*(PRB-\d+)[^|]*🟢 Resolved[^|]*\|[^|]*ITER-(\d+)[^|]*\|", prob):
    pid, res_i = m.group(1), int(m.group(2))
    if cur_i - res_i > 2:
        need(pid in mem, f"INV-5 {pid} resolved >2 iterations ago but not in MEMORY.md")

# INV-6: roadmap phase reflected in README.md and PROJECT.md
rm = re.search(r"Beta|Alpha|GA|Pre-Alpha|Pre-Launch|Launch|Scale", T.get("docs/ROADMAP.md", ""), re.I)
if rm:
    rp = rm.group(0)
    for f in ("docs/README.md", "docs/PROJECT.md"):
        if f in T: need(rp in T[f], f"INV-6 roadmap phase '{rp}' not reflected in {f}")

# INV-7: internal file links resolve
for f, t in T.items():
    d = os.path.dirname(f) or "."
    for lm in re.finditer(r"\]\((\.\./[^)#\s]+\.md|\./[^)#\s]+\.md)(#[^)]*)?\)", t):
        tgt = os.path.normpath(os.path.join(d, lm.group(1)))
        need(os.path.exists(tgt), f"INV-7 broken link in {f} -> {tgt}")

# INV-8: every **BOLD-CAPS** domain term is in GLOSSARY.md
COMMON = {"CLI","API","SQL","DDL","DML","HTTP","HTTPS","REST","gRPC","DNS","CPU","RAM",
    "GB","MB","KB","TB","SLA","SLO","SLI","GDPR","RBAC","ABAC","MVP","POC","PR","TBD",
    "N/A","KPI","GA","CI","CD","QA","JWT","SSO","YAML","JSON","XML","CSV","HTML","CSS",
    "EOF","UUID","PII","TTL","ACL","IAM","AWS","GCP","WS","SSE","OI","IV","SMS","ETF","US"}
glossary = T.get("docs/GLOSSARY.md", "")
terms = set()
for content in T.values():
    for m in re.finditer(r'\*\*([A-Z][A-Z\-]{1,}[A-Z])\*\*', content):
        terms.add(m.group(1))
for term in sorted(terms):
    if term not in COMMON:
        need(term in glossary, f"INV-8 BOLD-CAPS term '{term}' not in GLOSSARY.md")

# INV-9: every docs/*.md is registered in CONTROLLER.md
reg = T.get("docs/CONTROLLER.md", "")
for f in docs_files:
    if f == "docs/CONTROLLER.md": continue
    b = os.path.basename(f)
    need(f"`{b}`" in reg or f"]({b})" in reg or f"./{b}" in reg,
         f"INV-9 {b} not registered in CONTROLLER.md")

# INV-10: CHANGELOG.md has an [Unreleased] section
need("[Unreleased]" in T.get("docs/CHANGELOG.md", ""), "INV-10 CHANGELOG.md missing [Unreleased]")

# INV-11 (OptionPulse): the descriptive-only AI boundary (B-AI-1) must exist in BOUNDARIES.md
bnd = T.get("docs/BOUNDARIES.md", "")
need("B-AI-1" in bnd, "INV-11 B-AI-1 (descriptive-only AI) missing from BOUNDARIES.md")

# INV-12 (OptionPulse): SEBI compliance boundary B-CMP-1 must be present (no advice/IA crossing)
need("B-CMP-1" in bnd, "INV-12 B-CMP-1 (SEBI IA/RA advice line — no investment advice output) missing from BOUNDARIES.md")

fails = [x for x in fails if x]
if fails:
    print("❌ docs-sync: drift detected")
    for x in fails: print("   -", x)
    sys.exit(1)
print(f"✅ docs-sync: invariants green (version {ver}, {it})")
sys.exit(0)
