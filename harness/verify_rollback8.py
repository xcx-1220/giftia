"""Offline R3 deployment rehearsal. All code, checkpoints, databases and services are synthetic."""
import builtins
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, call

SCRIPT = Path(__file__).with_name("r3_deploy.py")
COMMIT = "8ad3a14c" * 5
EIGHTH = {"giftia/" + name for name in (
    "attention.py", "cadence.py", "cadence_weights.json", "character.py", "continuity.py",
    "project_material.py", "projects.py",
)}
NINTH = {"giftia/" + name for name in (
    "afterwards.py", "biography.py", "hobbies.py", "crafts.py", "hobby_practice.py",
    "turn_model.py", "turn_weights.json", "turntaking.py", "endings.py", "ending_weights.json",
)} | {"harness/web/"+name for name in ("window-motion.js","workshop.js","workshop.css")}
TENTH = {"giftia/" + name for name in (
    "encounters.py", "questions.py", "rapport.py", "rapport_weights.json",
    "shared_reading.py", "aesthetics.py", "duet.py", "studio_archive.py",
)} | {"harness/web/together.js", "harness/web/together.css"}
ELEVENTH = {"giftia/" + name for name in (
    "afterglow.py", "figures.py", "interests.py", "keepsakes.py", "self_image.py", "together.py",
    "phrasing.py", "phrasing_weights.json",
)} | {"harness/web/desk.js", "harness/web/desk.css"}
PROMOTED = {"giftia/lifespan.py"}
TWELFTH = {"giftia/" + name for name in (
    "ordinary.py", "ordinary_weights.json", "forms_of_address.py", "familiarity.py", "reading_trials.py", "inquiries.py",
    "studio_guard.py",
)}
ELEVENTH_INVENTORY = "98a0d44100e095fa82aff2c760ad47babfeb3ddac4e6c03ca6f0213a288f3a59"
TENTH_INVENTORY = "b3ce46a4dc79b2053aa08aa024ee5e54cbb3790c5010acace828e3bcd641343c"
NINTH_INVENTORY = "047bcbbd2e184bb02657aec3238eb0c4de85b08c16d08ec55282877afbfa93aa"
EXISTING = {"giftia/webgate.py", "harness/legacy_web.py"}
EIGHTH_INVENTORY = "4a9a8ea81faef71e7b5cf899b09296fad2e1c20c2ae637811375fbc28f8dc2c2"
# Sorted, newline-delimited paths in the last pre-R8 inventory after the window art update.
PREVIOUS_INVENTORY = "57b19b10258ef433a76fe0d1143ec027ff69da7d959d035fdfe630fe75912cff"


def release_module():
    """Load a private copy without editing sys.modules, sys.path, environment or system services."""
    fake = {"fcntl": SimpleNamespace(), "stage5_recovery": SimpleNamespace(sqlite_backup=Mock())}

    def local_import(name, *args, **kwargs):
        return fake[name] if name in fake else builtins.__import__(name, *args, **kwargs)

    module = ModuleType("_synthetic_r3_deploy")
    module.__file__ = str(SCRIPT)
    module.__builtins__ = dict(vars(builtins), __import__=local_import)
    exec(compile(SCRIPT.read_bytes(), str(SCRIPT), "exec"), vars(module))

    if os.name == "nt":
        # Serialized checkpoints are Linux paths. Only the surrounding physical temp tree is native.
        for key, paths in tuple(vars(module).items()):
            if isinstance(paths, tuple) and paths and all(isinstance(p, Path) for p in paths):
                setattr(module, key, tuple(PurePosixPath(p.as_posix()) for p in paths))

        def checkpoint_path(*parts):
            native = Path(*parts)
            return native if native.is_absolute() else PurePosixPath(native.as_posix())

        module.Path = checkpoint_path

    blocked = Mock(side_effect=AssertionError("No real command or network access during rehearsal"))
    module.subprocess = SimpleNamespace(run=blocked, check_output=blocked, CalledProcessError=subprocess.CalledProcessError)
    module.time = SimpleNamespace(sleep=Mock(side_effect=AssertionError("Unexpected retry")))
    for name in ("systemctl", "healthy", "verify_public", "await_health", "log"):
        setattr(module, name, Mock())
    module.active_jobs = Mock(return_value=0)
    module.tunnel_pid = Mock(return_value="417")
    return module


def payload(path, version):
    if path.suffix == ".py":
        guard = "# CREATE TABLE IF NOT EXISTS owner_password\n" if path.name == "release_config.py" else ""
        return (guard + f"version = {version!r}\n").encode()
    if path.suffix == ".json":
        return json.dumps({"version": version}).encode()
    if path.suffix == ".toml":
        return f'version = "{version}"\r\n'.encode()
    return f"{path} {version}".encode()


class Rollback8(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="rollback8-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.d = d = release_module()
        d.BASE = self.root / "installed/source"
        d.STATE = self.root / "state"
        d.DATA = self.root / "app/data"
        d.RELEASES = d.DATA / "releases"
        d.MANIFEST = d.STATE / "release.json"
        self.package = self.root / "package"
        for path in (d.BASE, d.STATE, d.RELEASES, self.package):
            path.mkdir(parents=True)
        self.paths = d.FILES + d.DEFAULTS
        self.names = {str(p) for p in d.FILES}
        self.defaults = {str(p) for p in d.DEFAULTS}
        self.samples = {p for p in self.paths if str(p) in self.defaults | {
            "giftia/lifespan.py", "giftia/self_image.py", "harness/web/desk.css", "giftia/phrasing_weights.json",
            "giftia/encounters.py", "harness/web/together.css", "giftia/rapport_weights.json",
            "giftia/brain.py", "giftia/cadence.py", "giftia/biography.py", "harness/web/window-motion.js", "harness/release_config.py", "giftia/inference.py",
            "harness/web/room.js", "harness/web/" + d.WINDOW_ART[0], "web/manifest.json",
        }}
        d.MANIFEST.write_text(json.dumps(dict(zip(("persona_file", "settings_file"),
                                                  (str(d.live_path(p)) for p in d.DEFAULTS)))), encoding="utf8")
        self.databases = [d.DATA / "giftia.db", d.STATE / "web.db", d.STATE / "web-sessions.db",
                          d.STATE / "web-revocations.db"]
        for db in self.databases:
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("CREATE TABLE fixture (v TEXT)")
                conn.execute("INSERT INTO fixture VALUES ('before')")
                conn.commit()
        d.sqlite_backup.side_effect = self.backup
        # Windows cannot fchown or replace an open NamedTemporaryFile. Exercise the same byte boundary.
        d.replace = Mock(side_effect=self.write)

    def write(self, path, data):
        self.assertTrue(path.resolve().is_relative_to(self.root), path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def backup(self, src, dst):
        self.assertIn(src, self.databases)
        self.assertEqual(dst.parent.parent, self.d.RELEASES)
        self.assertEqual(self.d.systemctl.call_args, call("stop"))
        with closing(sqlite3.connect(src)) as before, closing(sqlite3.connect(dst)) as after:
            before.backup(after)
            self.assertEqual(after.execute("PRAGMA quick_check").fetchone(), ("ok",))

    def seed(self, *, existing=()):
        for p in self.paths:
            self.write(self.package / p, payload(p, "eleven"))
            if str(p) not in TWELFTH or str(p) in existing:
                self.write(self.d.live_path(p), payload(p, "before"))
        self.unrelated = self.d.BASE / "giftia/local-only.py"
        self.write(self.unrelated, b"untouched")
        return [sha256(payload(p, "before").replace(b"\r\n", b"\n")).hexdigest() for p in self.d.DEFAULTS]

    def live(self):
        return {str(p): p.read_bytes() for p in (self.d.live_path(item) for item in self.paths) if p.is_file()}

    def checkpoint(self, names):
        folder = self.d.checkpoint()
        # Complete inventories, with a representative file from each generation and explicit missing entries.
        marks = dict.fromkeys(sorted(names))
        for name in sorted(names.intersection(map(str, self.samples))):
            body = payload(PurePosixPath(name), "saved")
            self.write(folder / "source" / name, body)
            marks[name] = sha256(body).hexdigest()
        self.save_marks(folder, marks)
        return folder, marks

    @staticmethod
    def save_marks(folder, marks):
        (folder / "files.json").write_text(json.dumps(marks), encoding="utf8")

    def test_release_inventory_and_source_coverage(self):
        self.assertEqual({str(p) for p in self.d.EIGHTH_FILES}, EIGHTH)
        self.assertEqual({str(p) for p in self.d.NINTH_FILES}, NINTH)
        self.assertEqual({str(p) for p in self.d.TENTH_FILES}, TENTH | EXISTING)
        self.assertEqual({str(p) for p in self.d.TENTH_EXISTING}, EXISTING)
        self.assertEqual({str(p) for p in self.d.ELEVENTH_FILES}, ELEVENTH | PROMOTED)
        self.assertEqual({str(p) for p in self.d.TWELFTH_FILES}, TWELFTH)
        self.assertEqual({str(p) for p in self.d.ELEVENTH_EXISTING}, PROMOTED)
        self.assertEqual(set(self.d.ELEVENTH_ASSETS), {"desk.js", "desk.css"})
        self.assertEqual(set(self.d.TENTH_ASSETS), {"together.js", "together.css"})
        self.assertEqual(set(self.d.NINTH_ASSETS), {"window-motion.js", "workshop.js", "workshop.css"})
        self.assertEqual(len(self.d.FILES), len(self.names))
        self.assertFalse(self.names & self.defaults)
        for p in self.paths:
            self.assertFalse(p.is_absolute())
            self.assertNotIn("..", p.parts)
            self.assertTrue((SCRIPT.resolve().parents[1] / p).is_file(), p)
        self.assertIn("harness/voice_guard.py", self.names)
        self.assertIn("harness/voice_phrasing.py", self.names)

    def test_deploy_then_rollback_keeps_new_database_rows_and_old_files(self):
        d = self.d
        existed = "giftia/familiarity.py"
        known = self.seed(existing={existed})
        original = self.live()
        d.deploy(self.package, COMMIT, known)
        folder, = d.RELEASES.iterdir()
        marks = json.loads((folder / "files.json").read_bytes())
        self.assertEqual(set(marks), self.names | self.defaults)
        self.assertEqual({key for key, value in marks.items() if value is None}, TWELFTH - {existed})
        self.assertEqual(marks[existed], sha256(payload(PurePosixPath(existed), "before")).hexdigest())
        self.assertEqual((folder / "commit").read_text().strip(), COMMIT)
        self.assertEqual(d.sqlite_backup.call_count, 4)
        for path in self.paths:
            self.assertEqual(d.live_path(path).read_bytes(), payload(path, "eleven"))
        for db in self.databases:
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("INSERT INTO fixture VALUES ('after')")
                conn.commit()
        d.rollback(folder)
        self.assertEqual(self.live(), original)
        self.assertEqual(self.unrelated.read_bytes(), b"untouched")
        d.verify_public.assert_called_with(previous_shell=True)
        self.assertEqual(d.systemctl.call_args_list, [call("stop"), call("start")]*2)
        for db in self.databases:
            for path, expected in [(db, [("before",), ("after",)]), (folder / db.name, [("before",)])]:
                with closing(sqlite3.connect(path)) as conn:
                    self.assertEqual(conn.execute("SELECT v FROM fixture ORDER BY rowid").fetchall(), expected)

    def test_public_failure_restores_all_code_and_removes_all_new_files(self):
        d = self.d
        self.seed()
        original = self.live()
        d.verify_public.side_effect = RuntimeError("synthetic asset mismatch")
        with self.assertRaisesRegex(RuntimeError, "synthetic asset mismatch"):
            d.deploy(self.package, COMMIT)
        self.assertEqual(self.live(), original)
        self.assertEqual(self.unrelated.read_bytes(), b"untouched")
        self.assertEqual(d.systemctl.call_args_list, [call("stop"), call("start")]*2)
        self.assertEqual(d.sqlite_backup.call_count, 4)
        folder, = d.RELEASES.iterdir()
        self.assertEqual(set(json.loads((folder / "files.json").read_bytes())), self.names)
        d.log.assert_called_with(recovered=True)

    def test_partial_write_failure_recovers_even_when_one_new_file_exists(self):
        d = self.d
        self.seed()
        original = self.live()
        failed = []

        def fail_once(path, data):
            if path.name == "reading_trials.py" and not failed:
                self.assertTrue(d.live_path("giftia/ordinary.py").is_file())
                failed.append(path)
                raise OSError("simulated write failure")
            self.write(path, data)

        d.replace.side_effect = fail_once
        with self.assertRaisesRegex(OSError, "simulated write failure"):
            d.deploy(self.package, COMMIT)
        self.assertEqual(self.live(), original)
        self.assertEqual(d.systemctl.call_args_list, [call("stop"), call("stop"), call("start")])

    def test_package_errors_precede_shutdown_and_snapshots(self):
        d = self.d
        hashes = self.seed()
        original = self.live()
        with self.assertRaises(ValueError):
            d.deploy(self.package, "not-a-commit")
        with self.assertRaises(RuntimeError):
            d.deploy(self.package, COMMIT, ["f"*64, hashes[1]])
        broken = self.package / "giftia/cadence.py"
        broken.write_text("def broken(", encoding="ascii")
        with self.assertRaises(SyntaxError):
            d.deploy(self.package, COMMIT)
        broken.unlink()
        with self.assertRaisesRegex(RuntimeError, "Missing or redirected"):
            d.deploy(self.package, COMMIT)
        self.assertEqual(self.live(), original)
        self.assertFalse(list(d.RELEASES.iterdir()))
        d.replace.assert_not_called()
        d.systemctl.assert_not_called()

    def test_payload_verifies_json_and_toml_before_touching_the_service(self):
        d = self.d
        weight, = [p for p in d.TWELFTH_FILES if p.suffix == ".json"]
        persona = d.DEFAULTS[0]
        paths = (weight, persona)
        for p in paths:
            self.write(self.package / p, payload(p, "eleven"))
        self.assertEqual(d.validate_payload(self.package, paths), {p: payload(p, "eleven") for p in paths})
        (self.package / weight).write_bytes(b'{"weights":')
        with self.assertRaises(json.JSONDecodeError):
            d.validate_payload(self.package, paths)
        (self.package / weight).write_bytes(payload(weight, "eight"))
        (self.package / persona).write_bytes(b"[broken")
        with self.assertRaises(ValueError):
            d.validate_payload(self.package, paths)
        d.systemctl.assert_not_called()
        d.replace.assert_not_called()

    def test_redirected_input_or_live_target_cannot_enter_a_release(self):
        d = self.d
        p = d.EIGHTH_FILES[0]
        self.write(self.package / p, payload(p, "eleven"))
        self.write(d.BASE / p, payload(p, "before"))
        self.package = self.redirect(self.package, self.package / p)
        with self.assertRaisesRegex(RuntimeError, "redirected"):
            d.validate_payload(self.package, (p,))
        # Check the destination separately with a pristine incoming file.
        other = self.root / "other"
        self.write(other / p, payload(p, "eleven"))
        d.BASE = self.redirect(d.BASE, d.BASE / p)
        with self.assertRaisesRegex(RuntimeError, "redirected"):
            d.validate_payload(other, (p,))
        d.systemctl.assert_not_called()
        d.replace.assert_not_called()

    def test_job_after_drain_prevents_changes_and_restarts_the_service(self):
        d = self.d
        self.seed()
        original = self.live()
        d.active_jobs.side_effect = [0, 1]
        with self.assertRaisesRegex(RuntimeError, "job arrived"):
            d.deploy(self.package, COMMIT)
        self.assertEqual(self.live(), original)
        d.replace.assert_not_called()
        d.sqlite_backup.assert_not_called()
        self.assertEqual(d.systemctl.call_args_list, [call("stop"), call("start")])

    def test_older_manifests_with_and_without_the_default_pair(self):
        d = self.d
        pre_twelfth = self.names - TWELFTH
        self.assertEqual(sha256("\n".join(sorted(pre_twelfth)).encode()).hexdigest(), ELEVENTH_INVENTORY)
        pre_eleventh = pre_twelfth - ELEVENTH - PROMOTED
        self.assertEqual(sha256("\n".join(sorted(pre_eleventh)).encode()).hexdigest(), TENTH_INVENTORY)
        pre_tenth = pre_eleventh - TENTH - EXISTING
        self.assertEqual(sha256("\n".join(sorted(pre_tenth)).encode()).hexdigest(), NINTH_INVENTORY)
        pre_ninth = pre_tenth - NINTH
        self.assertEqual(sha256("\n".join(sorted(pre_ninth)).encode()).hexdigest(), EIGHTH_INVENTORY)
        pre_eighth = pre_ninth - EIGHTH
        self.assertEqual(sha256("\n".join(sorted(pre_eighth)).encode()).hexdigest(), PREVIOUS_INVENTORY)
        pre_art = pre_eighth - {"harness/web/" + name for name in d.WINDOW_ART}
        pre_seventh = pre_art - {str(p) for p in d.SEVENTH_FILES}
        keep = d.live_path("giftia/familiarity.py")
        self.write(keep, b"outside old inventory")
        for era, keys in (("eleventh",pre_twelfth),("tenth", pre_eleventh), ("ninth", pre_tenth), ("eighth", pre_ninth), ("seventh", pre_eighth), ("before art", pre_art), ("sixth", pre_seventh)):
            for defaults in (False, True):
                with self.subTest(era=era, defaults=defaults):
                    wanted = keys | (self.defaults if defaults else set())
                    folder, _ = self.checkpoint(wanted)
                    for path in self.samples:
                        if str(path) in TWELFTH:
                            continue
                        self.write(d.live_path(path), payload(path, "current"))
                    d.restore_code(folder)
                    for path in self.samples:
                        if str(path) not in TWELFTH:
                            expected = "saved" if str(path) in wanted else "current"
                            self.assertEqual(d.live_path(path).read_bytes(), payload(path, expected))
                    self.assertEqual(keep.read_bytes(), b"outside old inventory")

    def test_unknown_partial_or_escaping_inventories_fail_before_any_write(self):
        d = self.d
        folder, good = self.checkpoint(self.names)
        partial = dict(good)
        partial.pop("giftia/character.py")
        for bad in (partial, {**good, "../unknown.py": None}, {**good, "giftia/custom.py": None},
                    {**good, (self.root / "unknown.py").as_posix(): None},
                    {**good, "config/persona.toml": "a"*64}):
            with self.subTest(extra=set(bad)-set(good)):
                self.save_marks(folder, bad)
                with self.assertRaises((RuntimeError, ValueError)):
                    d.restore_code(folder)
                d.replace.assert_not_called()
        for invalid in (self.root, d.RELEASES, d.RELEASES / "other"):
            invalid.mkdir(exist_ok=True)
            with self.assertRaises(ValueError):
                d.rollback(invalid)
        d.systemctl.assert_not_called()

    def test_corrupt_last_backup_or_missing_default_cannot_partially_restore(self):
        d = self.d
        folder, marks = self.checkpoint(self.names | self.defaults)
        self.save_marks(folder, {**marks, "config/persona.toml": None})
        with self.assertRaises((RuntimeError, ValueError)):
            d.restore_code(folder)
        self.save_marks(folder, marks)
        (folder / "source" / next(reversed(marks))).write_bytes(b"modified")
        with self.assertRaises((RuntimeError, ValueError)):
            d.rollback(folder)
        d.replace.assert_not_called()
        self.assertEqual(d.systemctl.call_args_list[-1], call("start"))

    def test_absent_marker_must_be_null_and_have_no_backing_file(self):
        d = self.d
        folder, original = self.checkpoint(self.names)
        entry = "giftia/cadence.py"
        live = d.live_path(entry)
        self.write(live, b"must remain")
        for invalid in (None, "", False, 0, [], {}, "z"*64):
            with self.subTest(invalid=invalid):
                self.save_marks(folder, {**original, entry: invalid})
                with self.assertRaises((RuntimeError, ValueError)):
                    d.restore_code(folder)
                self.assertEqual(live.read_bytes(), b"must remain")
                d.replace.assert_not_called()

    def redirect(self, folder, entry):
        original = self.root / ("detached-" + folder.name)
        original.write_bytes(entry.read_bytes())
        try:
            link = self.root / "temporary-link"
            link.symlink_to(original)
        except (NotImplementedError, OSError):
            # A Windows host may deny creating links. Scope the simulated link to this folder only.
            class LinkedPath(type(folder)):
                def is_symlink(self):
                    return self == entry or super().is_symlink()

                def resolve(self, *args, **kwargs):
                    if self == entry:
                        return original
                    return super().resolve(*args, **kwargs)

            return LinkedPath(folder)
        else:
            link.replace(entry)
            return folder

    def test_linked_backup_is_not_an_original_even_with_matching_digest(self):
        d = self.d
        folder, _ = self.checkpoint(self.names)
        folder = self.redirect(folder, folder / "source/giftia/cadence.py")
        with self.assertRaises((RuntimeError, ValueError)):
            d.restore_code(folder)
        d.replace.assert_not_called()

    def test_redirected_manifest_and_destination_are_rejected(self):
        d = self.d
        folder, _ = self.checkpoint(self.names)
        linked = self.redirect(folder, folder / "files.json")
        with self.assertRaisesRegex(RuntimeError, "manifest"):
            d.restore_code(linked)
        fresh, _ = self.checkpoint(self.names)
        target = d.BASE / "giftia/brain.py"
        self.write(target, b"keep")
        d.BASE = self.redirect(d.BASE, target)
        with self.assertRaisesRegex(RuntimeError, "Redirected"):
            d.restore_code(fresh)
        self.assertEqual(target.read_bytes(), b"keep")
        d.replace.assert_not_called()

    def test_directory_instead_of_final_file_is_rejected_before_any_write(self):
        d = self.d
        folder, _ = self.checkpoint(self.names)
        last = sorted(d.FILES, key=str)[-1]
        target = d.live_path(last)
        target.mkdir(parents=True)
        self.write(self.package / last, payload(last, "eight"))
        with self.assertRaises(RuntimeError):
            d.validate_payload(self.package, (last,))
        with self.assertRaises(RuntimeError):
            d.restore_code(folder)
        self.assertTrue(target.is_dir())
        d.replace.assert_not_called()
        d.systemctl.assert_not_called()

    def test_visibility_guard_checks_before_first_code_write(self):
        folder,_ = self.checkpoint(self.names-TWELFTH)
        with closing(sqlite3.connect(self.databases[0])) as db:
            db.execute("CREATE TABLE state(key TEXT,value TEXT)")
            db.execute("INSERT INTO state VALUES('studio-replies:v1:fixture','[1]')")
            db.commit()
        with self.assertRaisesRegex(RuntimeError, "private reply"):
            self.d.restore_code(folder)
        self.d.replace.assert_not_called()

    def test_password_guard_prevents_incompatible_auth_rollback(self):
        d = self.d
        folder, marks = self.checkpoint(self.names - TWELFTH - ELEVENTH - PROMOTED - TENTH - EXISTING - NINTH - EIGHTH)
        entry = "harness/release_config.py"
        legacy = b"# old auth implementation"
        (folder / "source" / entry).write_bytes(legacy)
        marks[entry] = sha256(legacy).hexdigest()
        self.save_marks(folder, marks)
        with closing(sqlite3.connect(d.STATE / "web-sessions.db")) as conn:
            conn.execute("CREATE TABLE owner_password (v TEXT)")
            conn.execute("INSERT INTO owner_password VALUES ('synthetic')")
            conn.commit()
        with self.assertRaisesRegex(RuntimeError, "credential"):
            d.restore_code(folder)
        d.replace.assert_not_called()

    def test_only_public_timed_out_get_retries(self):
        d = self.d
        for url, status, retries in [(d.ORIGIN+"/chat.js", 28, 2), (d.ORIGIN+"/chat.js", 22, 1),
                                     (d.LOOPBACK+"/api/health", 28, 1)]:
            with self.subTest(url=url, status=status):
                output = Mock(side_effect=[subprocess.CalledProcessError(status, "mock curl"), b"body"])
                d.subprocess.check_output = output
                if retries == 2:
                    self.assertEqual(d.read(url), b"body")
                else:
                    with self.assertRaises(subprocess.CalledProcessError):
                        d.read(url)
                self.assertEqual(output.call_count, retries)


if __name__ == "__main__":
    unittest.main()
