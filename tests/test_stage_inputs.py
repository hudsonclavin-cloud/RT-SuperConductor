"""scripts/hpc/stage_inputs.sh lists the right pseudopotentials, with find's options in order.

GNU find warns when a global option such as -maxdepth comes after a test such as -name,
but only when its standard input is a terminal (it defaults to -nowarn otherwise). So on
Hazel's login node every submission printed a warning, while a run with stdin from a file
or a pipe never shows one. The script is therefore run with a pseudo-terminal as stdin,
where the old line printed the warning; the order of the options is also checked in the
source, for systems whose find never warns.
"""

import os
import pty
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/hpc/stage_inputs.sh"

SCF_IN = """&CONTROL
  calculation = 'scf'
  pseudo_dir = './pp'
/
ATOMIC_SPECIES
  A  1.0  A.UPF
  B  1.0  b.upf

K_POINTS automatic
 2 2 2 0 0 0
"""


class StageInputsTests(unittest.TestCase):
    def run_script(self, run_dir):
        # A pseudo-terminal as stdin, as on a login node: GNU find warns only then.
        leader, follower = pty.openpty()
        try:
            return subprocess.run(
                ["bash", str(SCRIPT), str(run_dir), "scf"],
                capture_output=True, text=True, stdin=follower,
                # C locale: find translates its messages, and the check reads the English word.
                env={**os.environ, "HOME": "/nonexistent-home-for-test", "LC_ALL": "C"},
                timeout=60,
            )
        finally:
            os.close(follower)
            os.close(leader)

    def test_manifest_lists_top_level_pseudopotentials_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run"
            pp = run / "pp"
            (pp / "sub").mkdir(parents=True)
            (run / "scf.in").write_text(SCF_IN)
            (pp / "A.UPF").write_text("upper\n")
            (pp / "b.upf").write_text("lower\n")
            (pp / "sub" / "c.UPF").write_text("nested\n")
            (pp / "d.txt").write_text("not a pseudopotential\n")
            result = self.run_script(run)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = (run / "logs" / "staging-manifest.txt").read_text()
            listed = sorted(line.split()[-1] for line in manifest.splitlines()
                            if line.endswith((".UPF", ".upf")))
            self.assertEqual(listed, ["./pp/A.UPF", "./pp/b.upf"])
            self.assertNotIn("warning", result.stderr)

    def test_find_options_come_before_the_tests(self):
        source = SCRIPT.read_text()
        find_lines = [line for line in source.splitlines() if line.strip().startswith("find ")]
        self.assertEqual(len(find_lines), 1, find_lines)
        line = find_lines[0]
        self.assertEqual(line.count("-maxdepth"), 1, line)
        self.assertLess(line.index("-maxdepth"), line.index("-name"), line)


if __name__ == "__main__":
    unittest.main()
