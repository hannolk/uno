#!/usr/bin/env python3
"""Minimal Anki MCP CLI for uni-bot (http://127.0.0.1:3141/). Python 3.9 stdlib only."""
import argparse, base64, datetime, html, json, math, os, re, sys, urllib.error, urllib.request

URL = os.environ.get("ANKI_MCP_URL", "http://127.0.0.1:3141/")


class MCP:
    def __init__(self):
        self.sid, self.i = None, 0

    def _post(self, method, params=None):
        self.i += 1
        hdrs = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.sid:
            hdrs["Mcp-Session-Id"] = self.sid
        req = urllib.request.Request(
            URL, json.dumps({"jsonrpc": "2.0", "id": self.i, "method": method, "params": params or {}}).encode(), hdrs
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                self.sid = r.headers.get("Mcp-Session-Id", self.sid)
                raw = r.read().decode("utf-8", "replace")
        except urllib.error.URLError as e:
            raise RuntimeError("Anki MCP offline at %s — ask user to open Anki Desktop (%s)" % (URL, e))
        for line in raw.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
        return json.loads(raw)

    def connect(self):
        self._post("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "uni-bot", "version": "1.0"}})
        return self

    def call(self, name, args=None):
        res = self._post("tools/call", {"name": name, "arguments": args or {}})
        if "error" in res or res.get("result", {}).get("isError"):
            raise RuntimeError("Anki MCP %s failed: %s" % (name, res))
        txt = "\n".join(c.get("text", "") for c in res.get("result", {}).get("content", []) if c.get("type") == "text").strip()
        try:
            return json.loads(txt) if txt else res.get("result", {})
        except Exception:
            return txt


def find_notes(c, query, limit=1500):
    ids, off = [], 0
    while len(ids) < limit:
        r = c.call("find_notes", {"query": query, "limit": min(500, limit - len(ids)), "offset": off})
        batch = r.get("noteIds", []) if isinstance(r, dict) else []
        ids.extend(batch)
        if not isinstance(r, dict) or not r.get("hasMore") or not batch:
            break
        off += len(batch)
    return ids


def notes_info(c, nids):
    out = []
    for i in range(0, len(nids), 100):
        r = c.call("notes_info", {"notes": nids[i : i + 100]})
        out.extend(r.get("notes", []) if isinstance(r, dict) else [])
    return out


def clean_text(raw):
    s = re.sub(r"<img[^>]*>", " ", str(raw or ""), flags=re.I)
    lines = len(re.findall(r"<br\s*/?>|</div>|</li>|</p>|\n", s, flags=re.I)) + 1
    s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
    return s, lines


def cmd_check(c, args):
    """Combined deck health: >15s bloated cards + optional exam-day FSRS decay traps."""
    nids = find_notes(c, 'deck:"%s" -is:suspended' % args.deck)
    notes = notes_info(c, nids)
    bloated, cids, meta = [], [], {}

    for n in notes:
        f = n.get("fields", {})
        ft, _ = clean_text((f.get("Front") or {}).get("value", ""))
        bt, bl = clean_text((f.get("Back") or {}).get("value", ""))
        words = len(bt.split()) if bt else 0
        sec = round(words / 2.4 + max(0, bl - 1), 1)
        if words > 32 or sec > 15.0 or bl > 4 or ft.count("?") >= 2:
            bloated.append({"note_id": n["noteId"], "sec": sec, "words": words, "lines": bl, "front": ft[:110], "back": bt[:140]})
        for cid in n.get("cards", []):
            cids.append(cid)
            meta[cid] = {"note_id": n["noteId"], "front": ft[:110], "tags": n.get("tags", [])}

    bloated.sort(key=lambda x: -x["sec"])
    out = {"deck": args.deck, "active_notes": len(notes), "bloated_gt_15s": len(bloated), "worst_bloated": bloated[:25]}

    if args.exam_date:
        days = max(0, (datetime.date.fromisoformat(args.exam_date) - datetime.date.today()).days)
        states = []
        for i in range(0, len(cids), 100):
            r = c.call("get_card_memory_state", {"card_ids": cids[i : i + 100], "recompute": True})
            states.extend(r.get("cards", []) if isinstance(r, dict) else [])
        traps, at_risk = [], 0
        for s in states:
            if s.get("queue") == "suspended":
                continue
            stab = s.get("stability") or 0
            if stab <= 0:
                continue
            r_now = s.get("retrievability")
            t_now = float(s["elapsed_days"]) if s.get("elapsed_days") is not None else (9.0 * stab * (1.0 / r_now - 1.0) if r_now and 0 < r_now < 1 else 0.0)
            r_exam = math.pow(1.0 + (t_now + days) / (9.0 * stab), -1.0)
            if r_now is not None:
                r_exam = min(float(r_now), r_exam)
            if r_exam < args.min_r:
                at_risk += 1
                if s.get("queue") == "review" and (s.get("interval") or 0) > days:
                    traps.append({"card_id": s["card_id"], "r_exam": round(r_exam, 3), "ivl": s.get("interval"), **meta.get(s["card_id"], {})})
        traps.sort(key=lambda x: x["r_exam"])
        out["exam_radar"] = {"exam_date": args.exam_date, "days": days, "below_target": at_risk, "hidden_post_exam_traps": len(traps), "traps": traps[:30]}

    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_apply(c, args):
    if not args.confirmed:
        sys.exit("Refusing write without --confirmed (explicit student approval required).")
    spec = json.load(open(args.file, encoding="utf-8"))
    for m in spec.get("media", []):
        c.call("store_media_file", {"filename": m["filename"], "data": base64.b64encode(open(m["path"], "rb").read()).decode()})
    for item in spec.get("add", []):
        c.call("add_note", item)
    for item in spec.get("update", []):
        c.call("update_note_fields", item)
    for item in spec.get("set_due", []):
        c.call("card_set_due_date", item)
    for item in spec.get("forget", []):
        c.call("card_forget", item)
    if spec.get("suspend"):
        c.call("card_suspend", {"card_ids": spec["suspend"]})
    if spec.get("unsuspend"):
        c.call("card_unsuspend", {"card_ids": spec["unsuspend"]})
    if args.sync:
        c.call("sync", {})
    print(json.dumps({"ok": True, "synced": args.sync}))


def main():
    p = argparse.ArgumentParser(description="Minimal Anki MCP CLI for uni-bot.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("decks")
    sub.add_parser("current")
    sub.add_parser("sync")
    pc = sub.add_parser("check")
    pc.add_argument("--deck", required=True)
    pc.add_argument("--exam-date", help="YYYY-MM-DD for FSRS exam-day decay check")
    pc.add_argument("--min-r", type=float, default=0.90)
    pa = sub.add_parser("apply")
    pa.add_argument("--file", required=True)
    pa.add_argument("--confirmed", action="store_true")
    pa.add_argument("--sync", action="store_true")
    a = p.parse_args()
    c = MCP().connect()
    if a.cmd == "decks":
        print(json.dumps(c.call("list_decks", {"include_stats": True}), indent=2, ensure_ascii=False))
    elif a.cmd == "current":
        print(json.dumps(c.call("gui_current_card", {"include_answer": True}), indent=2, ensure_ascii=False))
    elif a.cmd == "sync":
        print(json.dumps(c.call("sync", {}), indent=2, ensure_ascii=False))
    elif a.cmd == "check":
        cmd_check(c, a)
    elif a.cmd == "apply":
        cmd_apply(c, a)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
