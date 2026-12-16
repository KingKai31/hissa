#!/usr/bin/env python
"""Hissa demo seed. Default: the four synthetic cases the screens show. --stage: the Akkalkot family walk-through.
One command, from the repo root:

    python -m uv run --project backend python scripts/demo_seed.py            # in-process against the dev DB
    python -m uv run --project backend python scripts/demo_seed.py --url http://127.0.0.1:8001

Needs the dev DB migrated (`alembic upgrade head`) and DEV_OPERATOR_KEY in .env. PDFs go to data/demo/.
All people, documents and keys are synthetic. The LLM-proposed share below is hard-coded to show that
the rules engine, not the proposer, decides.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import logging
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "backend", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from app import config, paths  # noqa: E402,F401  (loads .env, adds sibling packages to sys.path)

PARCEL = dict(state="MH", district="Solapur", taluka="Akkalkot", village="Hannur", survey_no="118", hissa_no="2")
DEATH = "2014-03-12"
FAMILY = [  # name, relation, residence (None = lives in the village)
    ("Sakubai Patil", "widow", None),
    ("Ramesh Patil", "son", None),                      # cultivating son
    ("Sunil Patil", "son", "Pune"),                     # migrated
    ("Anita Kulkarni", "daughter", "Kalaburagi"),       # married daughter, not on the record heir list
]


def write_demo_valuation(d: Path) -> None:
    """Synthetic guidance + comps relabelled so one synthetic village is 'Akkalkot / Hannur'."""
    from hissa_value.synth import generate
    g, c = generate(seed=0, n_comps=1500)
    mh = c[c.state == "mh"].groupby(["taluka", "village"]).size().sort_values()
    tal, vil = mh.index[-1]
    for df in (g, c):
        df.loc[df.taluka == tal, "taluka"] = "akkalkot"
        df.loc[(df.taluka == "akkalkot") & (df.village == vil), "village"] = "hannur"
    d.mkdir(parents=True, exist_ok=True)
    g.to_csv(d / "guidance.csv", index=False)
    c.to_csv(d / "comps.csv", index=False)
    (d / "SYNTHETIC").write_text("synthetic data relabelled for the demo\n")


def run_demo(c, out_dir: Path, async_http_factory, say=print, lender=None) -> dict:
    """`c`: sync client (httpx-like: get/post/put/patch) with the operator key; `lender`: same with a lender key.
    `async_http_factory()`: httpx.AsyncClient for the MCP backend adapter, same key."""
    import app.paths  # noqa: F401
    from hissa_intake import parse_mh, verify_detailed
    from hissa_mcp.backends import BackendClient
    from hissa_mcp.server import Deps, build_server
    from hissa_packets import LendabilityCard, card_pdf
    from mcp import Client
    from synth_doc import make_signed_712

    out_dir.mkdir(parents=True, exist_ok=True)
    res: dict = {}
    n = [0]

    def step(title: str):
        n[0] += 1
        say(f"\n=== Step {n[0]}: {title}")

    def ok(r, *codes):
        want = codes or (200, 201)
        assert r.status_code in want, f"{r.request.method} {r.request.url.path} -> {r.status_code} {r.text[:300]}"
        return r.json()

    def mcp_call(name: str, args: dict) -> dict:
        async def go():
            srv = build_server(Deps(backend=BackendClient(client=async_http_factory())))
            logging.getLogger().setLevel(logging.WARNING)  # the MCP server turns on INFO; keep the demo output clean
            async with Client(srv) as cl:
                r = await cl.call_tool(name, args)
            assert not r.is_error, r
            return r.structured_content
        return asyncio.run(go())

    def go_state(case_id, to, payload=None):
        v = ok(c.get(f"/cases/{case_id}"))["version"]
        r = ok(c.post(f"/cases/{case_id}/transitions", json={
            "to_state": to, "idempotency_key": f"demo-{case_id}-{to}", "expected_version": v,
            "payload": payload or {}}))
        say(f"  -> {r['state']} (v{r['version']})")

    def card(case_id, label):
        k = ok(lender.get(f"/cases/{case_id}/lendability"))
        o = ok(c.get(f"/cases/{case_id}/lendability"))
        assert "value" not in o and "value_data_source" not in o and o["title_status"] == k["title_status"]
        say(f"  Lendability card [{label}]: {k['title_status'].upper()} | {'; '.join(k['title_reasons'])}")
        say(f"    lender view:   heirs {k['heir_status']} | value: {k['value']['text']} ({k['value_data_source']} data)")
        say(f"    operator view: heirs {o['heir_status']} | no value fields (keys: {', '.join(sorted(o))[:60]}...)")
        pdf, _ = card_pdf(LendabilityCard.model_validate(k))
        (out_dir / f"lendability_{label}.pdf").write_bytes(pdf)
        return k

    # 1 ------------------------------------------------------------------------------------
    step("Create case (Akkalkot, Solapur, Maharashtra; survey 118/2)")
    case = ok(c.post("/cases", json={"parcel": PARCEL}))
    cid = case["id"]
    res["case_id"] = cid
    say(f"  case {cid} state={case['state']}")

    deceased = ok(c.post(f"/cases/{cid}/persons", json={"name": "Shivaji Patil", "relation": "owner",
                                                        "role": "deceased"}))
    ok(c.put(f"/cases/{cid}/persons/{deceased['id']}/profile",
             json={"gender": "M", "alive": False, "death_date": DEATH}))
    people = {}
    for name, rel, res_ in FAMILY:
        p = ok(c.post(f"/cases/{cid}/persons", json={"name": name, "relation": rel}))
        if res_:
            ok(c.patch(f"/cases/{cid}/persons/{p['id']}", json={"migrated": True, "residence": res_}))
        kind = "spouse_of" if rel == "widow" else "parent_of"
        a, b = (p["id"], deceased["id"]) if rel == "widow" else (deceased["id"], p["id"])
        ok(c.post(f"/cases/{cid}/relations", json={"from_person_id": a, "to_person_id": b, "kind": kind}))
        people[name] = p
    say(f"  owner Shivaji Patil died {DEATH}; heirs: " + ", ".join(f"{n_} ({r})" for n_, r, _ in FAMILY))
    go_state(cid, "INTAKE")

    # 2 ------------------------------------------------------------------------------------
    step("Intake a synthetic digitally-signed 7/12 (parse + verify offline)")
    pdf, root = make_signed_712(PARCEL["district"], PARCEL["taluka"], PARCEL["village"], PARCEL["survey_no"],
                                PARCEL["hissa_no"], "1.80.00", ["Shivaji Patil"])
    rec = parse_mh.parse_pdf(pdf, trust_roots=[root])
    ver = verify_detailed(rec)
    say(f"  parsed: survey {rec.survey_no}/{rec.hissa_no}, area {rec.area.hectares} ha, owners {rec.owners}")
    say(f"  verification: {ver.status.value}; signature trusted={rec.signature.trusted} intact={rec.signature.intact}")
    assert ver.status.value == "VERIFIED"
    from cryptography.hazmat.primitives import serialization
    from cryptography.x509 import load_der_x509_certificate
    rd = Path(tempfile.mkdtemp(prefix="hissa_demo_roots_"))
    (rd / "demo_root.pem").write_bytes(load_der_x509_certificate(root.dump()).public_bytes(
        serialization.Encoding.PEM))
    os.environ["HISSA_TRUST_ROOTS_DIR"] = str(rd)  # the MCP registry adapter's trust store
    via_mcp = mcp_call("registry_lookup", {"query": {**{k: PARCEL[k] for k in (
        "state", "district", "taluka", "village", "survey_no", "hissa_no")},
        "document_b64": base64.b64encode(pdf).decode()}})
    say(f"  MCP registry_lookup: {via_mcp['status']}, "
        f"verification={via_mcp['verification']}, owners={via_mcp['owners']}")
    ok(c.post(f"/cases/{cid}/documents", json={
        "type": "7/12", "sha256": hashlib.sha256(pdf).hexdigest(), "source": "synthetic_signed_pdf",
        "meta": {"verify_status": ver.status.value, "area_ha": float(rec.area.hectares), "irrigated": True,
                 "record": {"owners": rec.owners, "property_type": "separate",
                            # the applicant's heir list: the married daughter was left off
                            "listed_heirs": ["Sakubai Patil", "Ramesh Patil", "Sunil Patil"]}}}))
    go_state(cid, "HEIR_GRAPH")

    # 3 ------------------------------------------------------------------------------------
    step("Heir graph + stall codes + routing (MCP stall_codes -> hissa_case)")
    an = ok(c.get(f"/cases/{cid}/analysis"))
    say(f"  graph ok: {an['graph_ok']}  rules status: {an['rules_status']}  route: {an['route']}")
    for sc in an["stall_codes"]:
        say(f"  stall code {sc['code']}: {'; '.join(sc['evidence'])}")
    mc = mcp_call("stall_codes", {"case_id": cid})
    say(f"  via MCP: {[x['code'] for x in mc['codes']]} route={mc['route']}")
    assert an["graph_ok"] and {"migrant_heir", "daughter_not_listed"} <= {x["code"] for x in an["stall_codes"]}
    res["stall_codes"] = [x["code"] for x in an["stall_codes"]]
    go_state(cid, "REACH")

    # 4 ------------------------------------------------------------------------------------
    step("Per-heir notices (women only via sakhi / in person; the daughter via sakhi)")
    anita = people["Anita Kulkarni"]
    r = c.post(f"/cases/{cid}/persons/{anita['id']}/notices", json={"channel": "whatsapp", "via_initiator": True})
    say(f"  notice to the daughter via the initiator: refused {r.status_code} {r.json()['detail']['code']}")
    assert r.status_code == 422
    for name, rel, _ in FAMILY:
        woman = rel in ("widow", "daughter")
        ch = "sakhi" if woman else "whatsapp"
        nt = ok(c.post(f"/cases/{cid}/persons/{people[name]['id']}/notices", json={"channel": ch}))
        ok(c.post(f"/cases/{cid}/notices/{nt['id']}/acknowledge", json={"via": ch}))
        say(f"  {name}: notice via {ch}, acknowledged")
    go_state(cid, "SAMVAD")

    # 5 ------------------------------------------------------------------------------------
    step("Lendability card before consents")
    res["card_red"] = card(cid, "red")
    assert res["card_red"]["title_status"] == "red"

    # 6 ------------------------------------------------------------------------------------
    step("Consents (granted, then confirmed with the one-time token; women via sakhi)")
    for name, rel, _ in FAMILY:
        ch = "sakhi" if rel in ("widow", "daughter") else "whatsapp"
        cs = ok(c.post(f"/cases/{cid}/consents", json={
            "person_id": people[name]["id"], "decision": "granted", "channel": ch}))
        ok(c.post(f"/cases/{cid}/consents/{cs['id']}/confirm", json={"token": cs["confirmation_token"]}))
    st = mcp_call("consent_status", {"case_id": cid})
    say("  MCP consent_status: " + ", ".join(f"{x['status']}/{x['channel']}" for x in st["consents"]))
    assert all(x["status"] == "granted" for x in st["consents"])

    # 7 ------------------------------------------------------------------------------------
    step("compute_shares and check_proposal: no figure is released until every precondition holds")
    sh = mcp_call("compute_shares", {"case_id": cid})
    assert sh["available"] is False and sh["figures"] == [] and sh["unmet"]
    say(f"  compute_shares: withheld; {len(sh['unmet'])} preconditions unmet, e.g. {sh['unmet'][0]['code']}")
    ids = {k: v["id"] for k, v in people.items()}
    wrong = {ids["Ramesh Patil"]: "1/2", ids["Sunil Patil"]: "1/2"}  # LLM leaves out widow and daughter
    guess = {ids["Ramesh Patil"]: "1/4", ids["Sunil Patil"]: "1/4", ids["Anita Kulkarni"]: "1/4"}
    verdicts = []
    for label, proposal in (("sons 1/2 + 1/2 only", wrong), ("a guess at the true split", guess)):
        v = mcp_call("check_proposal", {"proposal": {"kind": "shares", "case_id": cid, "shares": proposal}})
        say(f"  LLM proposes {label} -> {v['verdict'].upper()}: {v['reason'][:80]}")
        assert v["verdict"] == "rejected" and "1/" not in v["reason"]
        verdicts.append(v["verdict"])
    res["verdicts"] = verdicts

    # 8 ------------------------------------------------------------------------------------
    step("Packet PDF (MH e-Hakk varas file) + family view")
    go_state(cid, "PACKET_READY")
    pk = ok(c.post(f"/cases/{cid}/packet"))
    for part, fn in ((pk["revenue"], "ehakk_packet.pdf"), (pk["family_view"], "family_view.pdf")):
        raw = base64.b64decode(part["pdf_b64"])
        assert raw[:5] == b"%PDF-" and hashlib.sha256(raw).hexdigest() == part["manifest"]["pdf_sha256"]
        (out_dir / fn).write_bytes(raw)
        say(f"  {part['kind']}: {len(raw):,} bytes sha256 {part['manifest']['pdf_sha256'][:16]}... -> {out_dir / fn}")
    mp = mcp_call("packet_render", {"case_id": cid})
    say(f"  MCP packet_render: ok={mp['ok']} kind={mp['kind']}")
    res["packet"] = pk["revenue"]["manifest"]

    # 9 ------------------------------------------------------------------------------------
    step("Lendability card: red -> amber -> green as the case advances")
    card(cid, "after_consents")
    go_state(cid, "HANDED_OVER")
    res["card_amber"] = card(cid, "amber")
    go_state(cid, "NOTICE_PERIOD")
    go_state(cid, "CERTIFIED", {"certificate_ref": "SYNTH-HEIRSHIP-2026-0001"})
    res["card_green"] = card(cid, "green")
    assert res["card_green"]["title_status"] == "green" and res["card_amber"]["title_status"] == "amber"
    say(f"\nDone. PDFs in {out_dir}")
    return res


SCREEN_DEATH = "2012-03-12"
# (survey, deceased, gender, tribal status, corrected death date); created last-to-first so the first tops the case list
SCREEN_CASES = [
    ("118", "Basappa Gowda", "M", "NOT_SCHEDULED_TRIBE", None),            # resolves; carries the mutation entry
    ("119", "Madaiah Naika", "M", "SCHEDULED_TRIBE", None),                # refuses by name
    ("120", "Ningamma Shetty", "F", "NOT_SCHEDULED_TRIBE", "2005-06-01"),  # suspends on the corrected date
    ("121", "Ramaiah Hegde", "M", "NOT_SCHEDULED_TRIBE", None),            # minor in the family, no court permission
]
MUTATION_SEARCH = {"register": "Register of Mutations (synthetic)", "searched_on": "2025-12-01"}


def seed_cases(c, say=print) -> list[str]:
    """The four cases of docs/DEMO_CASES.md, driven through the API. All people are synthetic."""
    def ok(r, *codes):
        assert r.status_code in (codes or (200, 201)), f"{r.request.url.path} -> {r.status_code} {r.text[:300]}"
        return r.json()

    ids: list[str] = []
    for survey, name, gender, tribe, corrected in reversed(SCREEN_CASES):
        cid = ok(c.post("/cases", json={"parcel": dict(
            state="KA", district="Mysuru", taluka="Nanjangud", village="Hullahalli",
            survey_no=survey, hissa_no="1")}))["id"]
        url = f"/cases/{cid}/lifecycle"
        dead = ok(c.post(f"/cases/{cid}/persons", json={"name": name, "relation": "owner", "role": "deceased"}))["id"]
        ok(c.put(f"/cases/{cid}/persons/{dead}/profile",
                 json={"gender": gender, "alive": False, "death_date": corrected or SCREEN_DEATH}))
        ok(c.put(f"{url}/route-facts", json={
            "state": "Karnataka", "land_class": "AGRICULTURAL", "personal_law": "HINDU",
            "tribal_status": tribe, "sixth_schedule": "NO"}))
        ok(c.post(f"{url}/deaths", json={"person_id": dead, "alleged": {"earliest": SCREEN_DEATH}}))
        if corrected:
            ok(c.put(f"{url}/deaths/{dead}/date", json={"alleged": {"earliest": corrected}}))
        if tribe == "SCHEDULED_TRIBE":  # refused outright: an ended case takes no further facts
            say(f"  survey {survey}: {name} -> {cid}")
            ids.insert(0, cid)
            continue
        facts: dict = {"in_heir_graph": [dead]}
        if survey == "121":
            widow = ok(c.post(f"/cases/{cid}/persons", json={"name": "Lakshmamma Hegde", "relation": "widow"}))["id"]
            facts |= {"heir_ids": [widow], "has_minor_heir": True, "alienation_intended": True,
                      "heir_recording": [{"person_id": widow, "status": "pending"}]}
        ok(c.patch(f"{url}/facts", json=facts))
        if survey == "118":
            ok(c.post(f"/cases/{cid}/documents", json={
                "type": "mutation", "sha256": hashlib.sha256(b"synthetic mutation entry").hexdigest(),
                "source": "synthetic", "meta": {"negative_searches": [MUTATION_SEARCH]}}))
        ok(c.post(f"{url}/advance"), 200, 409)  # a paused or refused case stays where it is
        say(f"  survey {survey}: {name} -> {cid}")
        ids.insert(0, cid)
    return ids


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="live backend base URL (default: run the app in-process)")
    ap.add_argument("--out", default=str(ROOT / "data" / "demo"))
    ap.add_argument("--stage", action="store_true", help="run the Maharashtra stage walk-through instead")
    a = ap.parse_args()
    key = os.environ.get("DEV_OPERATOR_KEY")
    if not key:
        sys.exit("DEV_OPERATOR_KEY is not set in .env (create one: cd backend && uv run python -m app.cli create-operator dev)")
    import logging
    import httpx
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not a.stage:
        if a.url:
            seed_cases(httpx.Client(base_url=a.url, headers={"X-API-Key": key}, timeout=120))
        else:
            from fastapi.testclient import TestClient
            from app.main import app
            with TestClient(app, headers={"X-API-Key": key}) as client:
                seed_cases(client)
        return
    os.environ["VALUATION_DATA_DIR"] = tempfile.mkdtemp(prefix="hissa_demo_val_")
    write_demo_valuation(Path(os.environ["VALUATION_DATA_DIR"]))
    lkey = os.environ.get("DEV_LENDER_KEY") or _create_dev_lender()
    hdr, lhdr = {"X-API-Key": key}, {"X-API-Key": lkey}
    if a.url:
        c = httpx.Client(base_url=a.url, headers=hdr, timeout=120)
        lender = httpx.Client(base_url=a.url, headers=lhdr, timeout=120)
        mk = lambda: httpx.AsyncClient(base_url=a.url, headers=hdr, timeout=120)  # noqa: E731
    else:
        from fastapi.testclient import TestClient
        from app.main import app
        c, lender = TestClient(app, headers=hdr), TestClient(app, headers=lhdr)
        mk = lambda: httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://hissa",  # noqa: E731
                                       headers=hdr, timeout=120)
    run_demo(c, Path(a.out), mk, lender=lender)


def _create_dev_lender() -> str:
    """Create a dev lender key and keep it in .env (git-ignored) as DEV_LENDER_KEY."""
    from app.db import get_sessionmaker
    from app.security import create_operator
    with get_sessionmaker().begin() as s:
        _, key = create_operator(s, "dev lender", role="lender")
    env = ROOT / ".env"
    txt = env.read_text(encoding="utf-8") if env.exists() else ""
    env.write_text(txt.rstrip("\r\n") + f"\nDEV_LENDER_KEY={key}\n", encoding="utf-8")
    return key


if __name__ == "__main__":
    main()
