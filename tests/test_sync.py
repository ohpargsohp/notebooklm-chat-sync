"""End-to-end tests of the scripts, as a new user's agent would run them. NotebookLM is replaced by tests/fake_nlm.

Setup:  python -m pip install ./tests/fake_nlm openpyxl      Run:  python -m unittest discover -s tests -v
"""
import base64, gzip, json, os, re, shutil, signal, socket, sqlite3, subprocess, sys, tempfile, time, unittest, uuid, zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(REPO, "skills", "notebooklm-chat-sync")
SCRIPTS = os.path.join(SKILL, "scripts")
FAKE = shutil.which("fake-nlm") or shutil.which("fake-nlm", path=os.path.dirname(sys.executable))


CHROME = shutil.which("fake-chrome") or shutil.which("fake-chrome", path=os.path.dirname(sys.executable))


def read(p):
    with open(p, encoding="utf-8-sig") as fh: return fh.read()
def load(p): return json.loads(read(p))
def dump(x, p):
    with open(p, "w", encoding="utf-8") as fh: json.dump(x, fh, ensure_ascii=False)


class Case(unittest.TestCase):
    LANG = "en"

    def setUp(self):
        if not FAKE: self.fail("fake-nlm is not installed: python -m pip install ./tests/fake_nlm")
        self.tmp = tempfile.mkdtemp(prefix="ncs 測試 ")          # a space and non-ASCII characters on purpose
        self.root = os.path.join(self.tmp, "NotebookLM-Chat-Sync")
        self.db = os.path.join(self.tmp, "nlm.json")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def run_(self, script, *args, fail="", ok=True, where=None, **env):
        e = {**os.environ, "NLM_EXE": FAKE, "FAKE_NLM_DB": self.db, "FAKE_NLM_FAIL": fail, "CHAT_SYNC_RETRY_WAIT": "0",
             "CHAT_SYNC_ROOT": self.root, "PYTHONDONTWRITEBYTECODE": "1", **env}
        p = subprocess.run([sys.executable, os.path.join(where or os.path.join(self.root, "sync"), script), *args],
                           capture_output=True, text=True, encoding="utf-8", env=e, timeout=180)
        out = p.stdout + p.stderr
        self.assertNotIn("Traceback", out)
        if ok is not None: self.assertEqual(p.returncode == 0, ok, out)
        return out

    def init(self, *a, **k): return self.run_("chat_sync.py", "init", "--root", self.root, "--lang", self.LANG, *a, where=SCRIPTS, **k)
    def sync(self, *a, **k): return self.run_("chat_sync.py", *a, **k)
    def ledger_file(self, root=None):
        r = root or self.root
        leg = os.path.join(r, "claude-chats-all", "uploaded_ledger.json")
        new = os.path.join(r, "state", "uploaded_ledger.json")
        return leg if (os.path.exists(leg) and not os.path.exists(new)) else new
    def ledger(self): return {e["id"]: e for e in load(self.ledger_file())["conversations"]}
    def notebooks(self): return {v["title"]: v["sources"] for v in load(self.db).values()}

    # ---- sample exports, one per AI ----
    def claude_zip(self, names=("Terraform state", "Trip ideas", "Long chat")):
        d = [{"uuid": str(uuid.uuid5(uuid.NAMESPACE_DNS, n)), "name": n, "updated_at": f"2026-12-0{i + 1}T10:00:00.123456+00:00", "chat_messages": [
              {"sender": "human", "text": "hello " + n, "created_at": "1"},
              {"sender": "assistant", "text": "x" * 900000 if n == "Long chat" else "reply", "created_at": "2"}]} for i, n in enumerate(names)]
        p = os.path.join(self.tmp, "claude.zip")
        with zipfile.ZipFile(p, "w") as z: z.writestr("conversations.json", json.dumps(d))
        return p
    def chatgpt_zip(self, n=4):
        d = [{"conversation_id": str(uuid.uuid5(uuid.NAMESPACE_URL, str(i))), "title": f"GPT chat {i}", "update_time": 1765000000 + i, "current_node": "2", "mapping": {
              "1": {"parent": None, "message": {"author": {"role": "user"}, "content": {"content_type": "text", "parts": [f"q{i}"]}}},
              "2": {"parent": "1", "message": {"author": {"role": "assistant"}, "content": {"content_type": "text", "parts": [f"a{i}"]}}}}} for i in range(n)]
        p = os.path.join(self.tmp, "gpt.zip")
        with zipfile.ZipFile(p, "w") as z: z.writestr("conversations-000.json", json.dumps(d))
        return p
    def gemini_json(self, n=4):
        p = os.path.join(self.tmp, "gem.json")
        dump({"data": [{"id": f"c_{i:016x}", "title": f"Gem {i}", "ts": [1765000000 + i, 0], "turns": [{"user": f"q{i}", "reply": f"a{i}", "time": 1765000000}]} for i in range(n)]}, p)
        return p
    def imported(self, source):
        script, args = {"claude": ("chat_sync.py", ("import-official", self.claude_zip())), "chatgpt": ("chatgpt_sync.py", ("import", self.chatgpt_zip())),
                        "gemini": ("gemini_sync.py", ("import", self.gemini_json()))}[source]
        return re.search(r"^NEXT .* plan (.+\.json)$", self.run_(script, *args), re.M).group(1)
    def assigned(self, export, notebook="AI｜Programming & tech"):
        self.sync("plan", export); c = os.path.join(self.tmp, "c.json"); dump({x["id"]: notebook for x in load(export)}, c)
        self.sync("assign", export[:-5] + ".assign.json", c, "--create")
        return export[:-5] + ".assign.json"
    def uploaded(self, source):
        e = self.imported(source); a = self.assigned(e); self.sync("upload", e, a); return e, a


class NewUser(Case):
    def test_every_source_from_import_to_replacement(self):
        self.assertIn("ledger exists: True", self.init())
        for source, n in (("claude", 3), ("chatgpt", 4), ("gemini", 4)):
            with self.subTest(source):
                e = self.imported(source); self.assertIn("LINT OK", self.sync("lint", e)); a = self.assigned(e)
                self.assertIn("LIMIT 2 reached", self.sync("upload", e, a, "--limit", "2"))
                self.assertIn(f"new {n - 2} | replaced 0 | empty 0 | failed 0", self.sync("upload", e, a))
                self.assertIn(f"'UNCHANGED': {n}", self.sync("plan", e))
                X = load(e); X[0]["updated_at"] = "2026-12-30T00:00:00.000000Z"; X[0]["text"] += "\nmore"; dump(X, e)   # the user continued one chat
                self.assertIn("'CHANGED': 1", self.sync("plan", e)); self.assertIn("replaced 1", self.sync("upload", e, a))
                before = sum(map(len, self.notebooks().values()))
                self.assertIn("DRY RUN", self.sync("delete-pending")); self.assertEqual(before, sum(map(len, self.notebooks().values())))
                self.sync("delete-pending", "--yes"); self.assertLess(sum(map(len, self.notebooks().values())), before)
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 2 + 3 + 4 + 4)   # the long chat is split into 3 parts

    def test_background_upload(self):
        self.init(); e = self.imported("gemini"); a = self.assigned(e); self.sync("bg", "upload", e, a, "--name", "t")
        for _ in range(60):
            st = self.sync("bg-status", "t")
            if '"state": "done"' in st: break
            time.sleep(0.5)
        self.assertIn('"state": "done"', st); self.assertEqual(len(self.ledger()), 4)

    def test_doctor(self):
        d = json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS))
        self.assertEqual((d["nlm_version"], d["installed_scripts"]["state"]), ("0.21.5", "missing")); self.assertIn("init", d["fix_scripts"])
        self.init(); d = json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS))
        self.assertEqual((d["installed_scripts"]["state"], d["ledger_entries"], d["language"]), ("same", 0, "en")); self.assertNotIn("fix_scripts", d); self.assertNotIn("warn_nlm_outdated", d)
        old_nlm = json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS, FAKE_NLM_VERSION="0.16.9"))
        self.assertIn("warn_nlm_outdated", old_nlm); self.assertIn("0.16.9", old_nlm["warn_nlm_outdated"]); self.assertIn("--upgrade", old_nlm["warn_nlm_outdated"])
        if os.name != "nt":
            os.chmod(self.root, 0o755); self.assertIn("warn_root_permissions", json.loads(self.sync("doctor")))
            os.chmod(self.root, 0o700); self.assertNotIn("warn_root_permissions", json.loads(self.sync("doctor")))
        self.assertIn("fix_auth", json.loads(self.run_("chat_sync.py", "doctor", fail="auth")))

    def test_not_signed_in_never_creates_an_empty_ledger(self):
        self.assertIn("no ledger was created", self.init(fail="auth"))


class Updates(Case):
    def test_a_change_in_only_a_browser_script_is_noticed(self):
        self.init(); p = os.path.join(self.root, "sync", "gemini_snippet.js"); s = read(p)
        with open(p, "w", encoding="utf-8", newline="\r\n") as fh: fh.write(s)                      # Windows line endings alone are no difference
        doc = lambda: json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS))
        self.assertEqual(doc()["installed_scripts"]["state"], "same")
        with open(p, "a", encoding="utf-8") as fh: fh.write("// old version\n")
        d = doc(); self.assertEqual((d["installed_scripts"]["state"], d["installed_scripts"]["different"]), ("outdated", ["gemini_snippet.js"]))
        self.assertIn("COPIED", self.init()); self.assertEqual(doc()["installed_scripts"]["state"], "same")

    def test_an_old_skill_copy_cannot_downgrade(self):
        self.init(); p = os.path.join(self.root, "sync", "chat_sync.py")
        with open(p, encoding="utf-8") as fh: s = fh.read()
        newer = re.sub(r'^SKILL_VERSION = "[^"]+"', 'SKILL_VERSION = "99.0.0"', s, flags=re.M)
        with open(p, "w", encoding="utf-8") as fh: fh.write(newer)
        self.assertIn("KEPT the scripts", self.init()); self.assertIn("99.0.0", read(p))
        self.assertIn("newer than this skill", json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS))["warn_scripts"])
        self.assertIn("COPIED", self.init("--force")); self.assertNotIn("99.0.0", read(p))

    def test_claude_sync_alias_and_v4_upgrade(self):
        # 1. Backward-compatible claude_sync.py shim works identically to chat_sync.py
        self.init()
        d_new = json.loads(self.run_("chat_sync.py", "doctor"))
        d_old = json.loads(self.run_("claude_sync.py", "doctor"))
        self.assertEqual((d_old["skill_version"], d_old["script_version"]), (d_new["skill_version"], d_new["script_version"]))
        # 2. Both CHAT_SYNC_ROOT and legacy CLAUDE_SYNC_ROOT resolve the data root
        d_env_new = json.loads(self.run_("chat_sync.py", "doctor", CHAT_SYNC_ROOT=self.root, CLAUDE_SYNC_ROOT=""))
        d_env_old = json.loads(self.run_("chat_sync.py", "doctor", CHAT_SYNC_ROOT="", CLAUDE_SYNC_ROOT=self.root))
        self.assertEqual(os.path.normcase(d_env_new["root"]), os.path.normcase(self.root))
        self.assertEqual(os.path.normcase(d_env_old["root"]), os.path.normcase(self.root))
        # 3. Upgrading from a v4.4.3 sync folder (only claude_sync.py, no chat_sync.py yet) detects outdated and upgrades cleanly
        sync_dir = os.path.join(self.root, "sync")
        os.remove(os.path.join(sync_dir, "chat_sync.py"))
        with open(os.path.join(sync_dir, "claude_sync.py"), "w", encoding="utf-8") as fh:
            fh.write('SKILL_VERSION = "4.4.3"\nVERSION = "2.19.0"\n')
        d_up = json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS))
        self.assertEqual((d_up["installed_scripts"]["state"], d_up["installed_scripts"]["installed"]), ("outdated", "4.4.3"))
        self.assertIn("COPIED", self.init())
        self.assertEqual(json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS))["installed_scripts"]["state"], "same")


class Failures(Case):
    def test_rebuild_never_saves_a_partial_ledger(self):
        self.init(); self.uploaded("gemini"); before = self.ledger()
        for fail in ("list:AI｜Programming & tech", "content:Gem 0"):
            with self.subTest(fail):
                out = self.sync("rebuild-ledger", "--force", fail=fail, ok=False)
                self.assertIn("nothing saved", out); self.assertEqual(self.ledger(), before)
        self.assertIn("UNREADABLE 1", self.sync("rebuild-ledger", "--force", "--allow-unreadable", fail="content:Gem 0")); self.assertEqual(len(self.ledger()), 3)
        self.sync("rebuild-ledger", "--force"); self.assertEqual(set(self.ledger()), set(before))

    def test_rebuild_finds_split_chats(self):
        self.init(); e, _ = self.uploaded("claude"); self.sync("rebuild-ledger", "--force")
        self.assertEqual(sorted(len(x["sources"]) for x in self.ledger().values()), [1, 1, 3]); self.assertIn("'UNCHANGED': 3", self.sync("plan", e))

    def test_rebuild_remembers_removed_duplicates(self):
        self.init(); e, _ = self.uploaded("gemini"); ids = os.path.join(self.tmp, "ids.txt"); led = self.ledger_file()
        with open(ids, "w", encoding="utf-8") as fh: fh.write(load(e)[0]["id"])
        self.sync("remove-dupes", ids, "--yes"); self.assertIn("'UNCHANGED': 4", self.sync("plan", e))
        self.assertIn("KEPT 1", self.sync("rebuild-ledger", "--force")); self.assertIn("'UNCHANGED': 4", self.sync("plan", e))
        os.remove(led); self.assertIn("KEPT 1", self.sync("rebuild-ledger", "--root", self.root)); self.assertIn("'UNCHANGED': 4", self.sync("plan", e))   # from the backup
        d = os.path.dirname(led); [os.remove(os.path.join(d, f)) for f in os.listdir(d) if f.startswith("uploaded_ledger")]
        self.assertIn("WARN: no readable old ledger", self.sync("rebuild-ledger", "--root", self.root)); self.assertIn("'NEW': 1", self.sync("plan", e))

    def test_a_damaged_official_export_does_not_hang(self):
        self.init(); m = [{"uuid": u, "parent_message_uuid": p, "sender": "human", "text": u, "created_at": "1"} for u, p in (("a", "b"), ("b", "a"))]
        f = os.path.join(self.tmp, "conversations.json"); dump([{"uuid": str(uuid.uuid4()), "name": "n", "updated_at": "2026-01-01T00:00:00Z", "current_leaf_message_uuid": "b", "chat_messages": m}], f)
        self.assertIn("IMPORTED 1", self.sync("import-official", f))

    def test_failed_upload_is_reported_and_retried_without_duplicates(self):
        self.init(); e = self.imported("chatgpt"); a = self.assigned(e)
        self.assertIn("failed 1", self.sync("upload", e, a, fail="add:GPT chat 1", ok=False))
        self.assertIn("new 1 | replaced 0 | empty 0 | failed 0", self.sync("upload", e, a))
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 4)

    def test_deleting_needs_yes(self):
        self.init(); e, a = self.uploaded("gemini"); self.assertIn("STOP", self.sync("upload", e, a, "--delete-old", ok=False))

    def test_delete_pending_deletes_only_what_the_user_saw(self):
        self.init(); e, a = self.uploaded("gemini"); X = load(e)
        X[0]["updated_at"] = "2026-12-30T00:00:00.000000Z"; X[0]["text"] += "\nmore0"; dump(X, e)
        self.sync("upload", e, a)
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 5)
        self.assertIn("STOP", self.sync("delete-pending", "--yes", ok=False))
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 5)
        self.assertIn("PENDING COUNT 1", self.sync("pending"))
        X[1]["updated_at"] = "2026-12-30T00:00:00.000000Z"; X[1]["text"] += "\nmore1"; dump(X, e)
        self.sync("upload", e, a)
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 6)
        out = self.sync("delete-pending", "--yes")
        self.assertIn("NOT DELETED 1", out)
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 5)
        self.assertIn("STOP", self.sync("delete-pending", "--yes", ok=False))
        self.assertIn("PENDING COUNT 1", self.sync("pending"))
        self.sync("delete-pending", "--yes")
        self.assertEqual(len(self.notebooks()["AI｜Programming & tech"]), 4)
        self.assertIn("PENDING COUNT 0", self.sync("pending"))


class Skips(Case):
    def classify(self, e, c):
        p = os.path.join(self.tmp, "c.json"); dump(c, p); self.sync("plan", e); a = e[:-5] + ".assign.json"; return a, self.sync("assign", a, p, "--create")

    def test_a_skipped_chat_is_not_offered_again_until_it_is_continued(self):
        self.init(); e = self.imported("gemini"); X = load(e); ids = [x["id"] for x in X]; nb = "AI｜Tech"
        a, out = self.classify(e, {ids[0]: nb, ids[1]: "SKIP", ids[2]: "（建議不匯入）", ids[3]: nb}); self.assertIn("REMEMBERED 2", out)
        self.assertIn("new 2 |", self.sync("upload", e, a)); self.assertIn("'NEW': 0, 'CHANGED': 0, 'UNCHANGED': 4", self.sync("plan", e))
        self.assertEqual(json.loads(self.sync("snippet", "gemini"))["known_conversations"], 4)       # so the browser does not fetch them either
        self.assertIn("SKIP COUNT 2", self.sync("skips")); self.sync("rebuild-ledger", "--force"); self.assertIn("SKIP COUNT 2", self.sync("skips"))
        self.sync("plan", e); self.assertIn("new 0 | replaced 0 | empty 0 | failed 0", self.sync("upload", e, a))
        X[1]["updated_at"] = "2027-01-01T00:00:00.000000Z"; dump(X, e); out = self.sync("plan", e)
        self.assertIn("'NEW': 1", out); self.assertIn("skipped before, continued since", out)
        a, _ = self.classify(e, {ids[1]: nb}); self.assertIn("failed 1", self.sync("upload", e, a, fail="add:Gem", ok=False))
        self.assertEqual(self.ledger()[ids[1]]["status"], "failed"); self.assertIn("new 1 |", self.sync("upload", e, a)); self.assertIn("SKIP COUNT 1", self.sync("skips"))

    def test_all_skipped_undo_and_never_an_uploaded_chat(self):
        self.init(); e = self.imported("gemini"); ids = [x["id"] for x in load(e)]
        self.assertIn("REMEMBERED 4", self.classify(e, {i: "SKIP" for i in ids})[1])
        self.assertIn("STOP", self.sync("unskip", ok=False)); self.assertIn("STOP", self.sync("unskip", "nope", ids[0], ok=False)); self.assertIn("SKIP COUNT 4", self.sync("skips"))
        self.sync("unskip", ids[0]); self.assertIn("'NEW': 1", self.sync("plan", e)); self.sync("unskip", "--all"); self.assertIn("'NEW': 4", self.sync("plan", e))
        a = self.assigned(e); self.sync("upload", e, a); X = load(e); X[0]["updated_at"] = "2027-01-01T00:00:00.000000Z"; dump(X, e)
        self.classify(e, {ids[0]: "SKIP"}); self.assertEqual(self.ledger()[ids[0]]["status"], "uploaded"); self.assertIn("SKIP COUNT 0", self.sync("skips"))


class GeminiMarkup(Case):
    REPLY = """Intro <Expansion term="K8s">a container platform</Expansion> done.

<Sequence>
  <Step subtitle="5 min" title="Install">
    Run `<Step title="code">` first
  </Step>
</Sequence>

<EntityCard entity_id="1" entity_type="place" title="Taipei 101"/>
<Image alt="long &quot;alt&quot;" caption="A map" src="http://googleusercontent.com/image_collection/1"/>
<AsyncImageGroup query={["cat photo","dog photo"]} layout="carousel"/>
<Chart content={{"data":[{"x":"a > b","y":16}]}}/>
<GenerateWidget component_placeholder_id="im_1" height="600px">
A slider for the price
</GenerateWidget>
<TemplateWidget header_title="Weather" surface="x">

</TemplateWidget>
<WritingBlock id="1" variant="standard">Dear team,

bye</WritingBlock>

```jsx
<FollowUp label="in code" query="stay"/>


<Step title="x">
```

<ElicitationsGroup message="Which one?">
  <Elicitation label="Plan A" query="hidden A"/>
  <Elicitation>Plan B</Elicitation>
</ElicitationsGroup>
<FollowUpPillGroup actions={[{"id":"1","label":"Pill","query":"hidden"}]}/>

A stray ``` in a sentence is no code block, and `` ` `` is code.
<Step title="3. One" title="Step 3: Two">
</Step>
<FollowUp label="Shall `I` go on?" query="hidden `code` go on"/>"""

    def test_visible_words_stay_and_the_markup_goes(self):
        self.init(); p = self.gemini_json(1); d = load(p); d["data"][0]["turns"][0]["reply"] = self.REPLY; dump(d, p)
        e = re.search(r"plan (.+\.json)", self.run_("gemini_sync.py", "import", p)).group(1); t = load(e)[0]["text"]
        code = self.REPLY[self.REPLY.index("```jsx"):self.REPLY.index("\n```\n") + 4]; self.assertIn(code, t); rest = t.replace(code, "")
        for w in ("K8s (a container platform) done.", "**Install** — 5 min", 'Run `<Step title="code">` first', "**Taipei 101**", "[image, not imported: A map]",
                  "[image, not imported: cat photo, dog photo]", 'Data: {"data":[{"x":"a > b","y":16}]}', "[interactive chart, not imported]\nA slider for the price",
                  "[interactive content, not imported: Weather]", "Dear team,\n\nbye", "[Suggested next question: Which one?]\n  - Plan A\n  - Plan B",
                  "[Suggested next questions]\n- Pill", "[Suggested next question: Shall `I` go on?]", "**3. One — Step 3: Two**", "bye\n\n"): self.assertIn(w, rest)
        self.assertNotIn("hidden", rest); self.assertNotRegex(re.sub("`[^`]*`", "", rest), r"</?[A-Z]"); self.assertIn("LINT OK", self.sync("lint", e))

    def test_lint_notices_a_component_nobody_has_seen_yet(self):
        self.init(); e = self.imported("gemini"); X = load(e); X[0]["text"] += '\n<BrandNewThing title="x"/>' * 5 + "\nVec<HashMap> is fine"; dump(X, e)
        self.assertIn("BrandNewThing", self.sync("lint", e, ok=False))


class Leftovers(Case):
    NB = "AI｜Programming & tech"
    def count(self): return len(self.notebooks()[self.NB])

    def test_every_kind_is_found_and_only_what_the_user_saw_is_deleted(self):
        self.init(); e = self.imported("chatgpt"); a = self.assigned(e); c = self.imported("claude"); ca = self.assigned(c)
        self.sync("upload", e, a, fail="half:GPT chat 1", ok=False)                               # kept under its temporary file name
        self.sync("upload", c, ca, fail="add:(part 3", ok=False); self.sync("upload", c, ca)      # parts 1 and 2 of the first try stay
        self.assertIn("Run leftovers", self.sync("pending"))
        g = self.imported("gemini"); ga = self.assigned(g)
        self.assertIn("after the upload", self.sync("upload", g, ga, "--limit", "1", fail="list-with:Gem 3", ok=False))   # added, but never recorded
        self.sync("upload", e, a); self.sync("upload", g, ga)
        d = load(self.db); own = next(v for v in d.values() if v["title"] == self.NB)["sources"]
        own += [{"id": "mine", "title": "my own notes", "content": "hello"}, {"id": "mine2", "title": "report_deadbeef.md", "content": "hello"},
                {"id": "other", "title": "other chat", "content": "# x\n- Link: https://claude.ai/chat/" + str(uuid.uuid4())}]; dump(d, self.db)
        self.assertIn("STOP", self.sync("leftovers", "--yes", ok=False)); self.assertEqual(self.count(), 4 + 5 + 4 + 4 + 3)
        out = self.sync("leftovers"); self.assertEqual(out.count("LEFTOVER "), 4 + 1, out); self.assertIn("DRY RUN", out); self.assertIn("UNKNOWN", out)
        self.assertEqual(self.count(), 20)
        self.sync("upload", e, a, "--reupload", load(e)[0]["id"], fail="half:GPT chat", ok=False)  # a new one the user has not seen
        out = self.sync("leftovers", "--yes"); self.assertIn("DELETED 4", out); self.assertIn("NOT DELETED 1", out)
        self.sync("leftovers"); self.assertIn("DELETED 1", self.sync("leftovers", "--yes"))
        self.assertEqual(self.count(), 5 + 4 + 4 + 3); self.assertNotIn("Run leftovers", self.sync("pending"))
        used = {s["id"] for x in self.ledger().values() for s in x["sources"]}
        self.assertEqual({s["id"] for s in self.notebooks()[self.NB]} - used, {"mine", "mine2", "other"})

    def test_records_of_leftovers_that_are_gone_are_cleaned(self):
        self.init(); e, _ = self.uploaded("gemini"); p = self.ledger_file()
        L = load(p); L["conversations"][0]["orphan_sources"] = [{"id": "gone", "title": "x"}]; dump(L, p)
        out = self.sync("leftovers", fail="list:" + self.NB); self.assertIn("UNREADABLE", out); self.assertIn("orphan_sources", read(p))   # not checked: keep
        self.assertIn("CLEANED 1", self.sync("leftovers")); self.assertNotIn("orphan_sources", read(p)); self.assertEqual(self.count(), 4)


class OneWriter(Case):
    def start(self, *a, slow="0.3"):
        e = dict(os.environ, NLM_EXE=FAKE, FAKE_NLM_DB=self.db, FAKE_NLM_SLOW=slow, CLAUDE_SYNC_ROOT=self.root, CLAUDE_SYNC_RETRY_WAIT="0")
        p = subprocess.Popen([sys.executable, os.path.join(self.root, "sync", "chat_sync.py"), *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=e)
        lk = os.path.join(self.root, "scratch", "ledger.lock")
        for _ in range(200):
            if os.path.exists(lk) and f"process {p.pid}," in read(lk): return p
            time.sleep(0.05)
        p.kill(); self.fail("the first command never took the lock: " + p.communicate()[0].decode("utf-8", "replace"))

    def test_a_second_foreground_upload_waits_its_turn(self):
        self.init(); e = self.imported("gemini"); a = self.assigned(e); g = self.imported("chatgpt"); ga = self.assigned(g)
        p = self.start("upload", e, a); out = self.sync("upload", g, ga, ok=False)
        self.assertIn("another command is writing the ledger", out); self.assertIn("upload (process", out)
        self.assertIn("PENDING COUNT", self.sync("pending"))                                      # reading is always allowed
        self.assertIn(b"new 4", p.communicate(timeout=120)[0]); self.sync("upload", g, ga); self.assertEqual(len(self.ledger()), 8)

    def test_a_killed_upload_frees_the_lock(self):
        self.init(); e = self.imported("gemini"); a = self.assigned(e); p = self.start("upload", e, a); p.kill(); p.communicate()
        time.sleep(1); self.sync("upload", e, a); self.assertEqual(len(self.ledger()), 4)


class Arguments(Case):
    def test_a_mistake_stops_before_anything_is_done(self):
        self.init(); e = self.imported("gemini"); a = self.assigned(e)
        for args, why in ((("upload", e, a, "--limt", "2"), "has no option --limt"), (("upload", e, a, "--limit"), "--limit needs a value"),
                          (("upload", e, a, "--limit", "--yes"), "--limit needs a value"), (("upload", e, a, "--limit", "two"), "needs a number"),
                          (("upload", e), "needs 2 file(s)"), (("upload", e, a, "extra"), "got 3"), (("uplod", e, a), "unknown command"),
                          (("delete-pending", "--yes=no"), "takes no value"), (("doctor", "--root"), "--root needs a value"),
                          (("sync-chrome", "--state"), "has no option --state"), (("bg", "upload", e, a, "--limt=2"), "has no option --limt")):
            with self.subTest(args[0] + " " + args[-1]):
                out = self.sync(*args, ok=False); self.assertIn("STOP", out); self.assertIn(why, out)
        self.assertIn("has no option --out", self.run_("gemini_sync.py", "import", self.gemini_json(), "--out", "x.json", ok=False))
        self.assertEqual(self.notebooks()["AI｜Programming & tech"], []); self.assertEqual(self.ledger(), {})

    def test_options_work_anywhere_and_with_an_equals_sign(self):
        self.init(); e = self.imported("gemini"); a = self.assigned(e)
        self.assertIn("LIMIT 1", self.sync("upload", "--limit=1", e, a)); self.assertIn("LIMIT 1", self.sync("upload", e, "--limit", "1", a)); self.assertEqual(len(self.ledger()), 2)
        self.assertIn("upload <export.json>", self.sync("upload", "--help")); self.assertEqual(len(self.ledger()), 2)

    def test_chrome_status_only_looks(self):
        self.init(); d = json.loads(self.sync("sync-chrome", "--status", "--port", "9", "--chrome", sys.executable))
        self.assertEqual((d["running"], d["profile_open"]), (False, False)); self.assertFalse(os.path.exists(os.path.join(self.root, "chrome-sync-profile")))


class Release(Case):
    def test_this_version_can_be_released(self):
        sys.path.insert(0, os.path.join(REPO, ".github")); import release; sys.path.pop(0)
        v = re.search(r'^SKILL_VERSION = "([\d.]+)"', read(os.path.join(SCRIPTS, "chat_sync.py")), re.M).group(1)
        title, notes = release.section(v, read(os.path.join(REPO, "CHANGELOG.md"))); self.assertTrue(title.startswith(f"v{v} — ")); self.assertIn("### Update", notes)
        with self.assertRaises(SystemExit): release.section("0.0.1", read(os.path.join(REPO, "CHANGELOG.md")))
        text = "## v2.0 — B\nnew\n## v1.0 — A\nold\n"; self.assertEqual((release.section("2.0", text), release.section("1.0", text)), (("v2.0 — B", "new\n"), ("v1.0 — A", "old\n")))
        with self.assertRaises(SystemExit): release.main("0.0.1")                                  # another version than the files
        sbom = release.build_sbom(v, "0" * 64, offline=True)
        self.assertEqual((sbom["bomFormat"], sbom["specVersion"], sbom["metadata"]["component"]["version"]), ("CycloneDX", "1.5", v))
        self.assertTrue({"openpyxl", "notebooklm-mcp-cli", "chrome-devtools-mcp"}.issubset({c["name"] for c in sbom["components"]}))
        self.assertIn("dependencies", sbom); self.assertIn("vulnerabilities", sbom)
        from openpyxl import load_workbook
        sbom_xlsx = os.path.join(self.tmp, "sbom.xlsx")
        release.write_sbom_xlsx(sbom, sbom_xlsx, bundled_files=[("notebooklm-chat-sync/SKILL.md", "MD", 1234, "a" * 64)])
        wb = load_workbook(sbom_xlsx)
        try:
            self.assertEqual(wb.sheetnames, ["Overview", "Vulnerabilities (CVE)", "Components (All)", "Bundled Files"])
            self.assertEqual(wb["Overview"]["B2"].value, "notebooklm-chat-sync")
            self.assertEqual(wb["Overview"]["B3"].value, v)
            self.assertGreaterEqual(wb["Components (All)"].max_row, 4)
            self.assertEqual(wb["Bundled Files"]["A2"].value, "notebooklm-chat-sync/SKILL.md")
        finally:
            wb.close()

    def test_deep_sbom_tree_notices_and_cve_mapping(self):
        sys.path.insert(0, SCRIPTS); import sbom_local as sb; sys.path.pop(0)
        dists = [
            {"name": "notebooklm-mcp-cli", "norm": "notebooklm-mcp-cli", "version": "0.21.5", "license": "MIT", "summary": "CLI", "purl": "pkg:pypi/notebooklm-mcp-cli@0.21.5", "requires": ["httpx"]},
            {"name": "httpx", "norm": "httpx", "version": "0.28.1", "license": "BSD", "summary": "HTTP", "purl": "pkg:pypi/httpx@0.28.1", "requires": ["httpcore"]},
            {"name": "httpcore", "norm": "httpcore", "version": "1.0.9", "license": "BSD", "summary": "Core", "purl": "pkg:pypi/httpcore@1.0.9", "requires": []},
            {"name": "pip", "norm": "pip", "version": "25.0", "license": "MIT", "summary": "pip", "purl": "pkg:pypi/pip@25.0", "requires": []},
        ]
        comps, edges = sb.resolve_python_tree(dists, "notebooklm-mcp-cli")
        self.assertEqual([c["name"] for c in comps], ["notebooklm-mcp-cli", "httpx", "httpcore"])
        self.assertEqual([c["depth"] for c in comps], ["direct", "transitive", "transitive"])
        self.assertEqual(edges["pkg:pypi/notebooklm-mcp-cli@0.21.5"], ["pkg:pypi/httpx@0.28.1"])
        tpn = "Name: ws\nURL: https://github.com/websockets/ws\nVersion: 8.23.1\nLicense: MIT\n\nName: zod\nVersion: 4.6.7\nLicense: MIT\n"
        parsed = sb.parse_third_party_notices(tpn)
        self.assertEqual([(p["name"], p["version"]) for p in parsed], [("ws", "8.23.1"), ("zod", "4.6.7")])
        ws_comp = {"name": "ws", "version": "8.23.1", "ecosystem": "npm", "type": "library", "depth": "bundled",
                   "parent": "chrome-devtools-mcp@1.17.0", "license": "MIT", "purl": "pkg:npm/ws@8.23.1", "summary": "Bundled", "scope": "optional"}
        osv_detail = {"id": "GHSA-test-1234", "aliases": ["CVE-2026-99999"], "database_specific": {"severity": "HIGH"},
                      "summary": "Synthetic DoS test", "affected": [{"package": {"name": "ws"}, "ranges": [{"events": [{"introduced": "8.0.0"}, {"fixed": "8.23.4"}]}]}]}
        v = sb._extract_osv_vuln(osv_detail, ws_comp)
        self.assertEqual((v["cve_id"], v["severity"], v["fixed_in"]), ("CVE-2026-99999", "HIGH", "8.23.4"))
        all_comps = comps + [ws_comp]
        cdx = sb.build_cyclonedx("5.0.1", all_comps, edges, [v], "completed via OSV.dev (4 packages queried)", "2027-01-03T00:00:00Z")
        self.assertEqual(len(cdx["vulnerabilities"]), 1)
        self.assertEqual(cdx["vulnerabilities"][0]["id"], "CVE-2026-99999")
        self.assertEqual(cdx["vulnerabilities"][0]["affects"][0]["ref"], "pkg:npm/ws@8.23.1")
        out_xlsx = os.path.join(self.tmp, "deep_sbom.xlsx")
        sb.write_sbom_xlsx(cdx, all_comps, [v], "completed via OSV.dev (4 packages queried)", out_xlsx,
                           overview_rows=[("Project", "notebooklm-chat-sync")],
                           fourth_sheet_title="Local Scripts", fourth_headers=["Script", "Version", "Bytes", "SHA-256"], fourth_rows=[["chat_sync.py", "3.0.1", 100, "a" * 64]])
        from openpyxl import load_workbook
        wb = load_workbook(out_xlsx)
        try:
            self.assertEqual(wb["Vulnerabilities (CVE)"]["A2"].value, "HIGH")
            self.assertEqual(wb["Vulnerabilities (CVE)"]["B2"].value, "CVE-2026-99999")
            self.assertEqual(wb["Vulnerabilities (CVE)"]["F2"].value, "8.23.4")
            ws_rows = [r for r in wb["Components (All)"].iter_rows(min_row=2, values_only=True) if r[3] == "ws"]
            self.assertEqual((ws_rows[0][6], ws_rows[0][7]), (1, "CVE-2026-99999"))
        finally:
            wb.close()

    def test_local_sbom_command_outputs_json_and_xlsx(self):
        self.init(); out_dir = os.path.join(self.tmp, "sbom_out")
        res = json.loads(self.sync("sbom", "--out", out_dir, "--offline", NLM_PYTHON=sys.executable))
        self.assertTrue(os.path.exists(res["json"])); self.assertTrue(os.path.exists(res["xlsx"]))
        self.assertGreaterEqual(res["scripts"], 8); self.assertGreaterEqual(res["total_components"], 2)
        self.assertEqual(res["cve_scan"], "skipped (offline mode)")
        bom = load(res["json"])
        self.assertEqual((bom["bomFormat"], bom["specVersion"]), ("CycloneDX", "1.5"))
        self.assertTrue(any(c["name"] == "chrome-devtools-mcp" and c["version"] == "1.17.0" for c in bom["components"]))
        from openpyxl import load_workbook
        wb = load_workbook(res["xlsx"])
        try:
            self.assertEqual(wb.sheetnames, ["Overview", "Vulnerabilities (CVE)", "Components (All)", "Local Scripts"])
            self.assertEqual(wb["Overview"]["B2"].value, "notebooklm-chat-sync")
            self.assertGreaterEqual(wb["Vulnerabilities (CVE)"].max_row, 2)
            self.assertGreaterEqual(wb["Components (All)"].max_row, 2)
            self.assertGreaterEqual(wb["Local Scripts"].max_row, 9)
        finally:
            wb.close()


class OldJobs(Case):
    def test_doctor_forgets_jobs_that_were_interrupted_long_ago(self):
        self.init(); d = os.path.join(self.root, "scratch", "bg"); os.makedirs(d, exist_ok=True)
        for name, at in (("old", "2026-01-01T00:00:00Z"), ("fresh", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))):
            dump({"name": name, "argv": ["doctor"], "status": "running", "started_at": at, "pid": 999999999, "log": "x"}, os.path.join(d, name + ".json"))
        self.assertEqual(json.loads(self.sync("doctor"))["bg_died"], ["fresh"])


class HoldChrome(Case):
    """sync-chrome --hold: the Chrome lives exactly as long as the command does."""
    def setUp(self):
        super().setUp(); self.init()
        with socket.socket() as s: s.bind(("127.0.0.1", 0)); self.port = str(s.getsockname()[1])
    def status(self): return json.loads(self.sync("sync-chrome", "--status", "--port", self.port))["running"]
    def hold(self, *a):
        p = subprocess.Popen([sys.executable, os.path.join(self.root, "sync", "chat_sync.py"), "sync-chrome", "--hold", "--port", self.port, "--chrome", CHROME, *a],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, CLAUDE_SYNC_ROOT=self.root))
        self.addCleanup(lambda: p.poll() is None and p.kill())
        for _ in range(60):
            if self.status(): break
        self.assertTrue(self.status()); self.assertIsNone(p.poll()); return p
    def ended(self, p, why):
        out = p.communicate(timeout=60)[0].decode("utf-8"); self.assertIn(why, out); self.assertNotIn("Traceback", out)
        self.assertFalse(self.status()); self.assertFalse(os.path.exists(os.path.join(self.root, "scratch", "sync-chrome.pid"))); return out

    def test_stop_from_another_command(self):
        p = self.hold(); again = json.loads(self.sync("sync-chrome", "--hold", "--port", self.port)); self.assertTrue(again["running"])   # already there: just says so
        a = load(os.path.join(self.root, "chrome-sync-profile", "started.json")); self.assertIn("--remote-debugging-address=127.0.0.1", a)
        self.assertTrue(json.loads(self.sync("sync-chrome", "--stop", "--port", self.port))["stopped"]); out = self.ended(p, "Chrome was closed")
        self.assertIn("do not wait for it to end", out); self.assertNotIn("check_survival", out)

    def test_the_time_is_up(self):
        self.ended(subprocess.Popen([sys.executable, os.path.join(self.root, "sync", "chat_sync.py"), "sync-chrome", "--hold", "--minutes", "0", "--port", self.port, "--chrome", CHROME],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, CLAUDE_SYNC_ROOT=self.root)), "the time is up")

    @unittest.skipIf(os.name == "nt", "Windows ends a program without telling it; there the agent closes the Chrome itself")
    def test_the_command_is_ended(self):
        p = self.hold(); p.send_signal(signal.SIGTERM); self.ended(p, "this command was stopped")

    @unittest.skipIf(os.name == "nt", "the lock is a file only Chrome itself can hold there")
    def test_a_profile_that_is_open_elsewhere_is_left_alone(self):
        d = os.path.join(self.root, "chrome-sync-profile"); os.makedirs(d); os.symlink(f"host-{os.getpid()}", os.path.join(d, "SingletonLock"))
        self.assertIn("Nothing was started", self.sync("sync-chrome", "--hold", "--port", self.port, "--chrome", CHROME, ok=False)); self.assertEqual(os.listdir(d), ["SingletonLock"])


class ReviewSheet(Case):
    def sheet(self, X, C):
        self.init(); e, c, o = (os.path.join(self.tmp, n) for n in ("e.json", "c.json", "r.xlsx")); dump(X, e); dump(C, c)
        self.run_("build_review_xlsx.py", e, c, o); return o, c

    def test_odd_titles_stay_text(self):
        from openpyxl import load_workbook
        titles = ['=HYPERLINK("http://x","click")', "=1+1", "bell\x07 and null\x00", "+1 plan", "normal"]
        o, _ = self.sheet([{"id": f"i{n}", "name": t, "text": f"# t\n## 🙋 User\n{t}\n"} for n, t in enumerate(titles)], {f"i{n}": "AI｜Tech" for n in range(5)})
        cells = [c for r in load_workbook(o)["Details"].iter_rows(min_row=2) for c in r]
        self.assertEqual([c.value for c in cells if c.data_type == "f"], []); self.assertIn("=1+1", [c.value for c in cells])

    def test_changes_are_read_back(self):
        from openpyxl import load_workbook
        o, c = self.sheet([{"id": "gem-c_1", "name": "a", "text": ""}, {"id": "gem-c_2", "name": "b", "text": ""}], {"gem-c_1": "AI｜A", "gem-c_2": "SKIP"})
        wb = load_workbook(o); ws = wb["Details"]; ws["D2"] = "AI｜B"; wb.save(o)
        self.assertIn("READ-BACK 1 changes", self.run_("build_review_xlsx.py", "--read", o, c)); self.assertEqual(load(c)["gem-c_1"], "AI｜B")


    def test_the_sheet_the_user_edited_is_never_lost(self):
        from openpyxl import load_workbook
        o, c = self.sheet([{"id": "gem-c_1", "name": "a", "text": ""}], {"gem-c_1": "AI｜A"}); e = os.path.join(self.tmp, "e.json")
        wb = load_workbook(o); wb["Details"]["D2"] = "AI｜B"; wb.save(o); cell = lambda p: load_workbook(p)["Details"]["D2"].value
        for args in ((e, c, o, "--read"), (o, "--read"), (e, c, "--raed", o), (e, c), (e, c, o, "--existing")):      # wrong: nothing happens
            self.assertIn("STOP", self.run_("build_review_xlsx.py", *args, ok=False)); self.assertEqual((cell(o), load(c)["gem-c_1"]), ("AI｜B", "AI｜A"))
        out = self.run_("build_review_xlsx.py", e, c, o); self.assertIn("holds 1 changes", out); self.assertIsNone(cell(o))      # built again: set aside
        self.run_("build_review_xlsx.py", e, c, o); old = sorted(f for f in os.listdir(self.tmp) if ".bak_" in f and f.endswith(".xlsx")); self.assertEqual(len(old), 2)
        old = next(p for p in (os.path.join(self.tmp, f) for f in old) if cell(p)); self.run_("build_review_xlsx.py", old, c, "--read"); self.assertEqual(load(c)["gem-c_1"], "AI｜B")

    def test_all_skipped_workbook_is_valid(self):
        from openpyxl import load_workbook
        o, c = self.sheet([{"id": "gem-c_1", "name": "hi", "text": ""}, {"id": "gem-c_2", "name": "test", "text": ""}], {"gem-c_1": "SKIP", "gem-c_2": "SKIP"})
        wb = load_workbook(o); ws = wb["Overview"]
        self.assertEqual(len(ws.tables), 0)
        vals = [row for row in ws.iter_rows(values_only=True)]
        self.assertEqual(vals[1][1], 0)
        self.assertFalse(any(isinstance(x, str) and "B2:B1" in x for r in vals for x in r))
        self.assertEqual(vals[2][1], 2)
        wb["Details"]["D2"] = "AI｜Tech"; wb.save(o); wb.close()
        self.assertIn("READ-BACK 1 changes", self.run_("build_review_xlsx.py", "--read", o, c))
        self.assertEqual(load(c)["gem-c_1"], "AI｜Tech")

    def test_read_back_preserves_timestamped_backups(self):
        from openpyxl import load_workbook
        o, c = self.sheet([{"id": "gem-c_1", "name": "a", "text": ""}], {"gem-c_1": "AI｜A"})
        for target in ("AI｜B", "AI｜C"):
            wb = load_workbook(o); wb["Details"]["D2"] = target; wb.save(o); wb.close()
            self.run_("build_review_xlsx.py", "--read", o, c)
        baks = sorted(f for f in os.listdir(self.tmp) if f.startswith("c.json.bak_") and f.endswith(".json"))
        self.assertEqual(len(baks), 2); self.assertEqual(load(os.path.join(self.tmp, baks[0]))["gem-c_1"], "AI｜A")
        self.assertEqual(load(os.path.join(self.tmp, baks[1]))["gem-c_1"], "AI｜B"); self.assertEqual(load(c)["gem-c_1"], "AI｜C")


class Antigravity(Case):
    def make_ag(self, name, chats):
        ag = os.path.join(self.tmp, name); os.makedirs(ag, exist_ok=True)
        con = sqlite3.connect(os.path.join(ag, "conversation_summaries.db"))
        con.execute("CREATE TABLE conversation_summaries (conversation_id text PRIMARY KEY, title text, last_modified_time text, workspace_uris text, parent_conversation_id text, nesting_depth int)")
        for cid, title, mtime, ws, parent, depth, tx_lines, full_lines in chats:
            con.execute("INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?)", (cid, title, mtime, ws, parent, depth))
            if tx_lines is not None:
                ld = os.path.join(ag, "brain", cid, ".system_generated", "logs"); os.makedirs(ld, exist_ok=True)
                with open(os.path.join(ld, "transcript.jsonl"), "w", encoding="utf-8") as fh:
                    for x in tx_lines: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
                if full_lines is not None:
                    with open(os.path.join(ld, "transcript_full.jsonl"), "w", encoding="utf-8") as fh:
                        for x in full_lines: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        con.commit(); con.close(); return ag

    def git(self, cwd, *args):
        p = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True)
        return p.stdout

    def test_two_pc_git_backup_import_upload_and_rebuild(self):
        self.init()
        u1, u2, sub = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
        ag_a = self.make_ag("ag_a", [
            (u1, "K8s GPU notes", "2027-01-01 10:00:00.1234567+00:00", '["file:///d%3A/myproj"]', "", 0,
             [{"type": "USER_INPUT", "created_at": "2027-01-01T10:00:00Z",
               "content": "<USER_REQUEST>\nhow to share GPU\n</USER_REQUEST>\n<ADDITIONAL_METADATA>ts</ADDITIONAL_METADATA>\n<USER_SETTINGS_CHANGE>Model changed</USER_SETTINGS_CHANGE>",
               "media": [{"uri": "C:/Users/secret/spec.pdf"}]},
              {"type": "PLANNER_RESPONSE", "created_at": "2027-01-01T10:00:05Z", "thinking": "internal", "tool_calls": [{"name": "ls"}]},
              {"type": "PLANNER_RESPONSE", "created_at": "2027-01-01T10:00:10Z", "content": "short...", "truncated_fields": ["content"]}],
             [{"type": "USER_INPUT", "content": "how to share GPU"}, {"type": "PLANNER_RESPONSE"}, {"type": "PLANNER_RESPONSE", "content": "Use time-slicing or MIG."}]),
            (sub, "Browser subagent", "2027-01-01 10:01:00Z", "", u1, 1,
             [{"type": "USER_INPUT", "content": "click"}, {"type": "PLANNER_RESPONSE", "content": "done"}], None),
        ])
        ag_b = self.make_ag("ag_b", [
            (u2, "Travel plan", "2027-01-02 08:00:00Z", "", "", 0,
             [{"type": "USER_INPUT", "created_at": "2027-01-02T08:00:00Z", "content": "Kyoto 5 days"},
              {"type": "PLANNER_RESPONSE", "created_at": "2027-01-02T08:00:05Z", "content": "Day 1: Arashiyama"}], None),
        ])
        bare = os.path.join(self.tmp, "remote.git"); os.makedirs(bare); self.git(bare, "init", "--bare", "-b", "main")
        pc_a = os.path.join(self.tmp, "pc_a"); pc_b = os.path.join(self.tmp, "pc_b")
        subprocess.run(["git", "clone", bare, pc_a], check=True, capture_output=True)
        for d in (pc_a,):
            self.git(d, "config", "user.name", "Test"); self.git(d, "config", "user.email", "t@example.com")
        out_a = self.run_("antigravity_sync.py", "export", pc_a, "--ag-dir", ag_a, "--host", "PC-A", "--git-push")
        self.assertIn("EXPORTED 1 changed", out_a); self.assertIn("GIT PUSH OK", out_a)
        subprocess.run(["git", "clone", bare, pc_b], check=True, capture_output=True)
        self.git(pc_b, "config", "user.name", "Test"); self.git(pc_b, "config", "user.email", "t@example.com")
        out_b = self.run_("antigravity_sync.py", "export", pc_b, "--ag-dir", ag_b, "--host", "PC-B", "--git-push")
        self.assertIn("EXPORTED 1 changed", out_b); self.assertIn("GIT PUSH OK", out_b)
        imp = self.run_("antigravity_sync.py", "import", pc_a, "--git-pull")
        self.assertIn("IMPORTED 2 conversations", imp)
        exp = re.search(r"^NEXT .* plan (.+\.json)$", imp, re.M).group(1)
        data = {x["id"]: x for x in load(exp)}
        self.assertEqual(set(data), {f"agy-{u1}", f"agy-{u2}"})   # subagent excluded
        self.assertIn("Use time-slicing or MIG.", data[f"agy-{u1}"]["text"])   # recovered from transcript_full.jsonl
        self.assertIn("how to share GPU", data[f"agy-{u1}"]["text"])
        for tag in ("<USER_REQUEST>", "<ADDITIONAL_METADATA>", "<USER_SETTINGS_CHANGE>"):
            self.assertNotIn(tag, data[f"agy-{u1}"]["text"])
        self.assertIn("[Attachment: spec.pdf]", data[f"agy-{u1}"]["text"])
        self.assertNotIn("C:/Users/secret", data[f"agy-{u1}"]["text"])
        self.assertEqual(data[f"agy-{u1}"]["project"], "myproj")
        self.assertIn("LINT OK", self.sync("lint", exp))
        a = self.assigned(exp, notebook="Antigravity｜Tech")
        self.assertIn("new 2 | replaced 0 | empty 0 | failed 0", self.sync("upload", exp, a))
        self.sync("rebuild-ledger", "--force")
        self.assertEqual(set(self.ledger()), {f"agy-{u1}", f"agy-{u2}"})
        self.assertIn("'UNCHANGED': 2", self.sync("plan", exp))

    def test_multi_pc_shared_state_pull_push_and_conflict_guards(self):
        # PC A initializes, uploads 4 Gemini chats, and pushes shared state to a bare Private Git Repo
        self.init(); self.uploaded("gemini")
        p_pol = os.path.join(self.root, "sync", "policy.json")
        pol = load(p_pol); pol["sync_chrome_port"] = 9333; dump(pol, p_pol)
        bare = os.path.join(self.tmp, "state_remote.git"); os.makedirs(bare); self.git(bare, "init", "--bare", "-b", "main")
        repo_a = os.path.join(self.tmp, "repo_a"); repo_b = os.path.join(self.tmp, "repo_b")
        subprocess.run(["git", "clone", bare, repo_a], check=True, capture_output=True)
        self.git(repo_a, "config", "user.name", "A"); self.git(repo_a, "config", "user.email", "a@example.com")
        out_push = self.sync("state-push", repo_a, "--host", "PC-A")
        self.assertIn("STATE-PUSH OK 4 entries", out_push); self.assertIn("GIT PUSH OK", out_push)
        # Sanitized shared policy must not leak PC A's storage_root or sync_chrome_port
        shared_pol = load(os.path.join(repo_a, "state", "policy.json"))
        self.assertNotIn("storage_root", shared_pol); self.assertNotIn("sync_chrome_port", shared_pol)
        # Brand-new PC B (no ledger yet) clones repo and pulls shared state in 1 step
        subprocess.run(["git", "clone", bare, repo_b], check=True, capture_output=True)
        self.git(repo_b, "config", "user.name", "B"); self.git(repo_b, "config", "user.email", "b@example.com")
        root_b = os.path.join(self.tmp, "root_b")
        # Before pulling, doctor on root_b reports both Mode A and Mode B guidance
        doc_new = json.loads(self.run_("chat_sync.py", "doctor", "--root", root_b))
        self.assertEqual(doc_new["ledger_entries"], 0); self.assertIn("Mode A", doc_new["fix_root"]); self.assertIn("state-pull", doc_new["fix_root"])
        out_pull = self.run_("chat_sync.py", "state-pull", repo_b, "--root", root_b)
        self.assertIn("STATE-PULL OK 4 entries", out_pull)
        self.assertEqual(load(os.path.join(root_b, "sync", "policy.json"))["storage_root"], root_b)
        doc_b = json.loads(self.run_("chat_sync.py", "doctor", "--root", root_b))
        self.assertEqual(os.path.normcase(doc_b["shared_state_repo"]), os.path.normcase(os.path.abspath(repo_b)))
        # PC B modifies its ledger (adds a 5th entry) -> doctor warns warn_state_unpushed before push
        led_b_p = self.ledger_file(root_b)
        led_b = load(led_b_p)
        led_b["conversations"].append({"id": "agy-new-from-b", "name": "From B", "status": "skipped_user", "snapshot_at": "2027-01-02T12:00:00Z"})
        dump(led_b, led_b_p)
        doc_b_dirty = json.loads(self.run_("chat_sync.py", "doctor", "--root", root_b))
        self.assertIn("warn_state_unpushed", doc_b_dirty)
        self.assertNotIn("fix_state_pull", doc_b_dirty)
        out_push_b = self.run_("chat_sync.py", "state-push", "--root", root_b, "--host", "PC-B")
        self.assertIn("STATE-PUSH OK 5 entries", out_push_b)
        doc_b_clean = json.loads(self.run_("chat_sync.py", "doctor", "--root", root_b))
        self.assertNotIn("warn_state_unpushed", doc_b_clean)
        # If PC A's local clone pulls PC B's commit (e.g. via antigravity_sync import --git-pull) without state-pull,
        # doctor detects offline drift and emits fix_state_pull
        self.git(repo_a, "pull", "--ff-only")
        doc_a_behind = json.loads(self.sync("doctor"))
        self.assertIn("fix_state_pull", doc_a_behind)
        self.assertNotIn("warn_state_unpushed", doc_a_behind)
        # PC A makes an unpushed local change and tries to push WITHOUT pulling -> divergence guard MUST STOP
        led_a_p = self.ledger_file()
        led_a = load(led_a_p)
        led_a["conversations"].append({"id": "agy-local-a", "name": "From A", "status": "skipped_user", "snapshot_at": "2027-01-02T12:05:00Z"})
        dump(led_a, led_a_p)
        doc_a_both = json.loads(self.sync("doctor"))
        self.assertIn("warn_state_unpushed", doc_a_both)
        self.assertIn("fix_state_pull", doc_a_both)
        err_div = self.sync("state-push", ok=False)
        self.assertIn("STOP: remote ledger", err_div)
        # PC A tries to state-pull while having unpushed local changes -> clobber guard MUST STOP
        err_clob = self.sync("state-pull", ok=False)
        self.assertIn("STOP: local ledger has unpushed changes", err_clob)
        # With --force, PC A pulls PC B's state cleanly and backs up its local ledger first
        out_pull_a = self.sync("state-pull", "--force")
        self.assertIn("BACKUP local ledger", out_pull_a); self.assertIn("STATE-PULL OK 5 entries", out_pull_a)
        self.assertIn("agy-new-from-b", self.ledger())
        self.assertEqual(load(p_pol)["sync_chrome_port"], 9333)   # PC A's local port preserved!
        doc_a_synced = json.loads(self.sync("doctor"))
        self.assertNotIn("warn_state_unpushed", doc_a_synced)
        self.assertNotIn("fix_state_pull", doc_a_synced)

    def test_setup_nlm_dry_run_and_duplicate_msix_warning(self):
        self.init()
        plan = json.loads(self.sync("setup-nlm"))
        self.assertFalse(plan["apply"])
        self.assertIn("Dry run", plan["note"])
        if os.name == "nt":
            self.assertTrue(plan["target_uv_tool_dir"].endswith(os.path.join(".local", "uv-tools")))
            self.assertTrue(plan["target_uv_python_dir"].endswith(os.path.join(".local", "uv-python")))
            self.assertTrue(any("UV_PYTHON_INSTALL_DIR" in ln for ln in plan["powershell_steps"]))
            # Simulate a stale MSIX LocalCache copy under fake LOCALAPPDATA -> doctor must emit warn_nlm_duplicate_msix
            fake_local = os.path.join(self.tmp, "fake_local")
            shadow = os.path.join(fake_local, "Packages", "Claude_testpkg", "LocalCache", "Roaming", "uv", "tools", "notebooklm-mcp-cli", "Lib", "site-packages", "notebooklm_mcp_cli-0.16.9.dist-info")
            os.makedirs(shadow, exist_ok=True)
            doc = json.loads(self.run_("chat_sync.py", "doctor", LOCALAPPDATA=fake_local))
            self.assertIn("warn_nlm_duplicate_msix", doc)
            self.assertIn("setup-nlm --apply --clean-old", doc["warn_nlm_duplicate_msix"])


class CollectChunks(Case):
    def test_help_and_reassembly_with_tag_and_padding(self):
        self.init()
        self.assertIn("Reassemble chunks", self.run_("collect_chunks.py", "--help"))
        self.assertIn("STOP: usage", self.run_("collect_chunks.py", "10", ok=False))
        payload = {"data": [{"id": "c_1", "title": "Hello 測試"}]}
        b64 = base64.b64encode(gzip.compress(json.dumps(payload, ensure_ascii=False).encode("utf-8"))).decode("ascii")
        mid = len(b64) // 2
        cdir = os.path.join(self.tmp, "chunks"); os.makedirs(cdir)
        with open(os.path.join(cdir, "old.txt"), "w", encoding="utf-8") as fh: fh.write("CHUNK:oldtag:0|AAAA#PAD###")
        with open(os.path.join(cdir, "c0.json"), "w", encoding="utf-8") as fh: json.dump([{"type": "text", "text": f"CHUNK:t42:0|{b64[:mid]}"}], fh)
        with open(os.path.join(cdir, "c1.txt"), "w", encoding="utf-8") as fh: fh.write(f"CHUNK:t42:1|{b64[mid:]}#PAD#######")
        out = os.path.join(self.tmp, "out.json")
        self.assertIn("OK items 1", self.run_("collect_chunks.py", str(len(b64)), "2", out, "t42", "--dir", cdir))
        self.assertEqual(load(out), payload)


class Consoles(Case):
    """An English Windows console cannot encode Chinese (cp1252). Reproduced on every system through PYTHONIOENCODING."""
    def test_non_english_titles_do_not_crash_any_script(self):
        env = dict(PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        self.init(**env); e = self.imported("gemini"); X = load(e); X[0]["name"] = "京都行程 🗾"; dump(X, e)
        for a in (("plan", e), ("lint", e)): self.sync(*a, **env)
        c, o = os.path.join(self.tmp, "c.json"), os.path.join(self.tmp, "確認表.xlsx"); dump({x["id"]: "AI｜旅遊" for x in X}, c)
        self.run_("build_review_xlsx.py", e, c, o, **env)
        from openpyxl import load_workbook
        wb = load_workbook(o); wb["Details"]["D2"] = "AI｜生活"; wb.save(o); self.run_("build_review_xlsx.py", "--read", o, c, **env)
        self.assertIn("STOP missing chunks", self.run_("collect_chunks.py", "10", "1", o, "測試", ok=False, **env))


class DataFolder(Case):
    def test_an_explicit_folder_without_a_ledger_is_not_replaced_by_another_one(self):
        other = os.path.join(self.tmp, "home"); led = os.path.join(other, "Data", "Claude", "claude-chats-all"); os.makedirs(led)
        dump({"conversations": []}, os.path.join(led, "uploaded_ledger.json"))
        d = json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS, HOME=other, USERPROFILE=other)); self.assertIsNone(d["root"]); self.assertEqual(d["root_proposed"], self.root)

    def test_custom_root_remembered_and_legacy_data_claude_compat(self):
        fake_home = os.path.join(self.tmp, "home_user")
        custom_root = os.path.join(self.tmp, "MyCustomSync")
        os.makedirs(fake_home, exist_ok=True)
        # 1. Neutral default suggestion has no 'Claude' in path
        sys.path.insert(0, SCRIPTS); import chat_sync as cs; sys.path.pop(0)
        old_env = {k: os.environ.pop(k, None) for k in ("CHAT_SYNC_ROOT", "CLAUDE_SYNC_ROOT")}
        old_home = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
        try:
            os.environ["HOME"] = fake_home; os.environ["USERPROFILE"] = fake_home
            self.assertTrue(cs.default_new_root().endswith("NotebookLM-Chat-Sync"))
        finally:
            for k, v in old_env.items():
                if v is not None: os.environ[k] = v
            for k, v in old_home.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
        # 2. init --root <custom_root> writes <custom_root>/state/uploaded_ledger.json and saves pointer in ~/.notebooklm-chat-sync/config.json
        self.run_("chat_sync.py", "init", "--root", custom_root, "--lang", "en", where=SCRIPTS,
                  CHAT_SYNC_ROOT="", CLAUDE_SYNC_ROOT="", HOME=fake_home, USERPROFILE=fake_home)
        self.assertTrue(os.path.exists(os.path.join(custom_root, "state", "uploaded_ledger.json")))
        cfg_p = os.path.join(fake_home, ".notebooklm-chat-sync", "config.json")
        self.assertTrue(os.path.exists(cfg_p))
        self.assertEqual(os.path.normcase(load(cfg_p)["root"]), os.path.normcase(os.path.abspath(custom_root)))
        # 3. Subsequent doctor with NO --root and NO CHAT_SYNC_ROOT automatically finds custom_root
        doc = json.loads(self.run_("chat_sync.py", "doctor", where=SCRIPTS,
                                   CHAT_SYNC_ROOT="", CLAUDE_SYNC_ROOT="", HOME=fake_home, USERPROFILE=fake_home))
        self.assertEqual(os.path.normcase(doc["root"]), os.path.normcase(os.path.abspath(custom_root)))
        # 4. Legacy <root>/claude-chats-all/uploaded_ledger.json continues working in-place without moving files
        legacy_root = os.path.join(self.tmp, "LegacyData", "Claude")
        leg_dir = os.path.join(legacy_root, "claude-chats-all"); os.makedirs(leg_dir, exist_ok=True)
        dump({"schema": 1, "conversations": [{"id": "leg-1", "name": "Old", "status": "skipped_user", "snapshot_at": "2026-12-01T00:00:00Z"}]},
             os.path.join(leg_dir, "uploaded_ledger.json"))
        self.run_("chat_sync.py", "init", "--root", legacy_root, where=SCRIPTS, CHAT_SYNC_ROOT=legacy_root)
        doc_leg = json.loads(self.run_("chat_sync.py", "doctor", "--root", legacy_root, where=SCRIPTS, CHAT_SYNC_ROOT=legacy_root))
        self.assertEqual(doc_leg["ledger_entries"], 1)
        self.assertFalse(os.path.exists(os.path.join(legacy_root, "state", "uploaded_ledger.json")))


class Languages(Case):
    ZH = re.compile("[\u4e00-\u9fff]")

    def test_english_user_gets_no_chinese(self):
        self.init(); pol = load(os.path.join(self.root, "sync", "policy.json"))
        self.assertEqual(pol["language"], "en"); self.assertIsNone(self.ZH.search(json.dumps(pol["categories"], ensure_ascii=False)))
        for s in ("claude", "chatgpt", "gemini"): self.uploaded(s)
        for srcs in self.notebooks().values():
            for x in srcs:
                self.assertIsNone(self.ZH.search(x["title"] + x["content"][:2000]), x["title"])
                later_part = re.search(r"\(part [2-9] of", x["title"])
                self.assertIn("(continued from the previous part)" if later_part else "\n- Last updated: 202", x["content"][:2000])

    def test_a_folder_made_before_4_2_stays_chinese(self):
        self.init(); p = os.path.join(self.root, "sync", "policy.json"); d = load(p); del d["language"]; dump(d, p)
        e, _ = self.uploaded("gemini"); t = load(e)[0]["text"]
        for w in ("- 最後更新：2025-12-06\n", "- 連結：https://gemini.google.com/app/", "## 🙋 使用者（"): self.assertIn(w, t)
        self.sync("rebuild-ledger", "--force"); self.assertEqual(len(self.ledger()), 4)

    @unittest.skipIf(os.name == "nt", "TZ is a POSIX setting")
    def test_gemini_times_use_the_local_time_zone(self):
        self.init(); self.run_("gemini_sync.py", "import", self.gemini_json(1), TZ="America/New_York")
        d = os.path.join(self.root, "exports", "gemini"); self.assertIn("User (2025-12-06 00:46)", load(os.path.join(d, os.listdir(d)[0]))[0]["text"])


class Snippets(Case):
    def test_known_chats_language_and_path(self):
        self.init(); self.uploaded("gemini")
        for s in ("claude", "chatgpt", "gemini"):
            with self.subTest(s):
                info = json.loads(self.sync("snippet", s, "--auto-download", "--as-function"))
                self.assertTrue(os.path.realpath(info["source_path"]).startswith(os.path.realpath(tempfile.gettempdir())))
                self.addCleanup(shutil.rmtree, os.path.dirname(info["source_path"]), ignore_errors=True)
                if os.name != "nt": self.assertEqual(os.stat(os.path.dirname(info["source_path"])).st_mode & 0o077, 0)   # private to this user
                js = read(info["source_path"]); self.assertEqual(js, read(info["function"])); self.assertIn("return 'started v'", js)
                if s == "claude": self.assertIn("const LANG = 'en';", js)
                if s == "gemini": self.assertEqual(info["known_conversations"], 4); self.assertIn("c_0000000000000003", js)

    def test_a_reformatted_script_stops_instead_of_using_the_defaults(self):
        self.init(); p = os.path.join(self.root, "sync", "claude_snippet.js"); s = read(p)
        for old, new in (("const LANG = 'zh-TW';", 'const LANG = "zh-TW";'), ("const AUTO_DOWNLOAD = false;", "const AUTO_DOWNLOAD=false;"), ("const KNOWN = {", "const KNOWN =\n  {")):
            self.assertIn(old, s)
            with open(p, "w", encoding="utf-8") as fh: fh.write(s.replace(old, new))
            self.assertIn("STOP: could not find", self.sync("snippet", "claude", "--auto-download", ok=False))

    def test_mcp_config(self):
        self.init(); d = json.loads(self.sync("sync-chrome", "--mcp-config")); a = d["fallback_mode_3"]["mcp_server"]["args"]
        self.assertEqual(d["mcp_server"]["args"][-1], "--browser-url=http://127.0.0.1:9222"); self.assertIn("--hold", d["each_run"][0])
        self.assertIn("chrome-devtools-mcp@1.17.0", d["mcp_server"]["args"]); self.assertIn("chrome-devtools-mcp@1.17.0", a); self.assertNotIn("@latest", json.dumps(d))
        p = os.path.join(self.root, "sync", "policy.json"); pol = load(p); pol["sync_chrome_port"] = 9333; dump(pol, p)      # remembered for every command
        self.assertIn(":9333", self.sync("sync-chrome", "--mcp-config")); self.assertEqual(json.loads(self.sync("sync-chrome", "--status"))["port"], 9333)
        self.assertEqual(json.loads(self.sync("sync-chrome", "--status", "--port", "9444"))["port"], 9444)
        self.assertTrue(any(x.startswith("--userDataDir=") for x in a)); self.assertEqual(any("mock-keychain" in x for x in a), os.name != "nt")


class Package(unittest.TestCase):
    def test_versions_agree(self):
        self.assertTrue(os.path.exists(os.path.join(REPO, "SECURITY.md")))
        v = re.search(r'^SKILL_VERSION = "([^"]+)"', read(os.path.join(SCRIPTS, "chat_sync.py")), re.M).group(1)
        self.assertEqual(v, load(os.path.join(REPO, ".claude-plugin", "plugin.json"))["version"])
        for f in ("SKILL.md", "SKILL-TW.md"):
            t = read(os.path.join(SKILL, f)); self.assertIn(f'version: "{v}"', t); self.assertIn(f"v{v}", t.split("\n# ", 1)[1][:120])
        for f in ("README.md", "README-TW.md"): self.assertIn(f"release-v{v}-", read(os.path.join(REPO, f)))

    def test_script_table_matches_the_scripts(self):
        t = read(os.path.join(SKILL, "SKILL.md"))
        for f in os.listdir(SCRIPTS):
            if not f.endswith((".py", ".js")): continue
            v = re.search(r"^(?:const )?VERSION = ['\"]([\d.]+)|VERSION ([\d.]+)", read(os.path.join(SCRIPTS, f)), re.M)
            self.assertTrue(f"| `{f}` | {v.group(1) or v.group(2)} |" in t, f"{f}: SKILL.md lists another version")

    def test_every_document_has_both_languages_and_working_links(self):
        docs = [os.path.join(d, f) for d in (SKILL, os.path.join(SKILL, "references")) for f in os.listdir(d) if f.endswith(".md")]
        for p in docs:
            if not p.endswith("-TW.md"):
                tw = p[:-3] + "-TW.md"; self.assertTrue(os.path.exists(tw), tw)
                count = lambda q: len(re.findall(r"^#+ ", re.sub(r"```.*?```", "", read(q), flags=re.S), re.M)); self.assertEqual(count(p), count(tw), p)
        for p in docs + [os.path.join(REPO, f) for f in ("README.md", "README-TW.md", "AGENTS.md")]:
            for link in re.findall(r"\]\(([^)#\s]+)\)", re.sub(r"`[^`\n]*`", "", read(p))):
                if "://" not in link: self.assertTrue(os.path.exists(os.path.join(os.path.dirname(p), link)), f"{p}: {link}")
        raw_prefix = "https://raw.githubusercontent.com/ohpargsohp/notebooklm-chat-sync/main/"
        for link in re.findall(r"\]\(([^)\s]+)\)", read(os.path.join(REPO, "llms.txt"))):
            if link.startswith(raw_prefix):
                self.assertTrue(os.path.exists(os.path.join(REPO, link[len(raw_prefix):])), f"llms.txt: {link}")


    def test_both_readmes_say_the_same(self):
        en, tw = (read(os.path.join(REPO, f)) for f in ("README.md", "README-TW.md"))
        for name, pattern in (("headings", r"^#+ "), ("table rows", r"^\|"), ("list items", r"^(?:- |\d\. )"), ("code blocks", r"^```"), ("images", r"<img ")):
            self.assertEqual(len(re.findall(pattern, en, re.M)), len(re.findall(pattern, tw, re.M)), name)
        for mark in "✅🟡⚪": self.assertEqual(en.count(mark), tw.count(mark), mark)       # the support table
        for s in (en, tw):                                                              # links inside the page
            heads = {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", s, re.M)}
            for a in re.findall(r"\]\(#([^)]+)\)", s): self.assertIn(a, heads)


if __name__ == "__main__":
    unittest.main()
