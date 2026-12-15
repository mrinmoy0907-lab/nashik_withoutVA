"""Admin APIs: P-02 rules & settings, P-06 feeds, P-07 forecast accuracy, users, audit, AI log."""
import copy

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..auth import current_user, require, ROLE_NAMES
from ..engine import ops, rules as rule_engine
from ..engine.loop import engine
from ..services import forecast as fc_svc

router = APIRouter()


def W():
    return engine.world


@router.get("/api/rules")
async def rules(user=Depends(current_user)):
    out = []
    for r in sorted(W().d["rules"].values(), key=lambda r: r["id"]):
        out.append({**r, "summary": rule_engine.plain_language(r)})
    return out


@router.post("/api/rules/preview")
async def rule_preview(body: dict, user=Depends(current_user)):
    return {"summary": rule_engine.plain_language(body)}


@router.put("/api/rules/{rid}")
async def rule_save(rid: str, body: dict, user=Depends(require("R8"))):
    """Save & activate: new version goes live at next refresh, previous version kept, change logged."""
    w = W()
    old = w.d["rules"].get(rid)
    new = {k: v for k, v in body.items() if k not in ("history", "summary", "version", "draft")}
    new["id"] = rid
    if old:
        hist = old.get("history", []) + [{k: v for k, v in old.items() if k != "history"}]
        new["history"] = hist[-20:]
        new["version"] = old.get("version", 1) + 1
        new["draft"] = old.get("draft")
    else:
        new["history"], new["version"] = [], 1
    for f in ("name", "type", "severity"):
        if not new.get(f):
            raise HTTPException(400, f"Missing {f}")
    if not new.get("owner"):
        raise HTTPException(400, "Every rule needs an owner department (or 'zone')")
    new["updated_by"] = user["id"]
    new["updated"] = w.iso()
    w.save("rules", new)
    ops.audit(w, user, "rule.save_activate", "rule", rid, {k: v for k, v in (old or {}).items() if k != "history"}, {k: v for k, v in new.items() if k != "history"})
    return {**new, "summary": rule_engine.plain_language(new)}


@router.post("/api/rules/{rid}/rollback")
async def rule_rollback(rid: str, user=Depends(require("R8"))):
    w = W()
    r = w.d["rules"][rid]
    if not r.get("history"):
        raise HTTPException(400, "No previous version")
    prev = r["history"][-1]
    new = {**prev, "history": r["history"][:-1], "version": r["version"] + 1, "updated_by": user["id"], "updated": w.iso()}
    w.save("rules", new)
    ops.audit(w, user, "rule.rollback", "rule", rid, r["version"], prev.get("version"))
    return new


@router.post("/api/rules/{rid}/approve_draft")
async def rule_approve_draft(rid: str, user=Depends(require("R8"))):
    w = W()
    r = w.d["rules"][rid]
    d = r.get("draft")
    if not d:
        raise HTTPException(400, "No draft")
    r["approved_capacity"] = d.get("zone_capacity")
    r["draft"] = None
    r["version"] = r.get("version", 1) + 1
    w.save("rules", r)
    ops.audit(w, user, "rule.approve_draft", "rule", rid, None, d)
    return r


@router.get("/api/settings")
async def settings(user=Depends(current_user)):
    return W().settings


@router.put("/api/settings")
async def settings_save(body: dict, user=Depends(require("R8"))):
    w = W()
    old = copy.deepcopy(w.settings)
    s = {**w.settings, **{k: v for k, v in body.items() if k != "id"}, "id": "settings"}
    if "risk_weights" in body:
        tot = sum(float(v) for v in body["risk_weights"].values())
        if tot <= 0:
            raise HTTPException(400, "Weights must add to more than 0")
        s["risk_weights"] = {k: float(v) / tot for k, v in body["risk_weights"].items()}
    w.save("settings", s)
    ops.audit(w, user, "settings.save", "settings", "settings", {k: old.get(k) for k in body}, {k: s.get(k) for k in body})
    return s


@router.get("/api/playbooks")
async def playbooks(user=Depends(current_user)):
    return list(W().d["playbooks"].values())


@router.get("/api/templates")
async def templates(user=Depends(current_user)):
    return list(W().d["message_templates"].values())


@router.get("/api/feeds")
async def feeds(user=Depends(current_user)):
    w = W()
    out = []
    for f in w.feeds.values():
        out.append({k: v for k, v in f.items() if k != "history"} | {"last": w.tsec_to_iso(f["last_tsec"]) if f["last_tsec"] is not None else None})
    integ = round(100 * sum(w.integration_samples) / max(len(w.integration_samples), 1), 1)
    return {"feeds": out, "integration_health_pct": integ, "target_pct": 99}


@router.get("/api/feeds/{fid}")
async def feed(fid: str, user=Depends(current_user)):
    w = W()
    f = w.feeds[fid]
    return {**f, "history": f["history"][::-1], "events": db.query_events(ref=fid, limit=50)}


@router.post("/api/feeds/{fid}/outage")
async def feed_outage(fid: str, body: dict, user=Depends(require("R8", "R2"))):
    w = W()
    w.feeds[fid]["outage"] = bool(body.get("on", True))
    ops.audit(w, user, "feed.outage", "feed", fid, None, w.feeds[fid]["outage"])
    return {"id": fid, "outage": w.feeds[fid]["outage"]}


@router.get("/api/forecast_admin/accuracy")
async def accuracy(user=Depends(current_user)):
    w = W()
    return {"engine": engine.forecaster.engine, "trained_at": engine.forecaster.trained_at, "train_rows": engine.forecaster.train_rows,
            "train_seconds": engine.forecaster.train_seconds, "by_engine": fc_svc.accuracy(w), "gate": fc_svc.gate_status(w)}


@router.post("/api/forecast_admin/retrain")
async def retrain(body: dict = None, user=Depends(require("R8"))):
    w = W()
    extra = engine.forecaster.live_training_rows(w) if (body or {}).get("include_live", True) else None
    engine.forecaster.train(w, extra=extra)
    engine.forecaster.run_all(w)
    ops.audit(w, user, "forecast.retrain", "forecast", None, None, {"rows": engine.forecaster.train_rows})
    return {"engine": engine.forecaster.engine, "train_rows": engine.forecaster.train_rows, "live_rows": int(len(extra[0])) if extra else 0}


@router.get("/api/users")
async def users(user=Depends(require("R8", "R1"))):
    return [{k: v for k, v in u.items() if k != "password"} | {"role_name": ROLE_NAMES.get(u["role"])} for u in W().d["users"].values()]


@router.post("/api/users")
async def user_save(body: dict, user=Depends(require("R8"))):
    w = W()
    if body.get("role") not in ROLE_NAMES:
        raise HTTPException(400, "role")
    old = w.d["users"].get(body["id"], {})
    u = {"id": body["id"], "name": body.get("name", body["id"]), "role": body["role"], "dept": body.get("dept"),
         "password": body.get("password") or old.get("password") or "kumbh123", "two_factor": body.get("two_factor", body["role"] in ("R1", "R8"))}
    w.save("users", u)
    ops.audit(w, user, "user.save", "user", u["id"], {k: v for k, v in old.items() if k != "password"}, {k: v for k, v in u.items() if k != "password"})
    return {k: v for k, v in u.items() if k != "password"}


@router.get("/api/audit")
async def audit_log(limit: int = 300, entity: str = None, ref: str = None, user=Depends(require("R8", "R1"))):
    return db.query_audit(limit, entity, ref)


@router.get("/api/assistant/log")
async def qa(user=Depends(require("R8", "R1", "R2"))):
    return db.query_qa()
