import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASH = str(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe") if os.name == "nt" else shutil.which("bash")


@unittest.skipUnless(BASH and Path(BASH).is_file(), "Bash is required")
class AwsPathTests(unittest.TestCase):
    def test_local_files_and_aws_resource_paths(self):
        with tempfile.TemporaryDirectory(prefix="aws paths ") as directory:
            fixture = Path(directory) / "input with spaces.json"
            fixture.write_text('{"Value":"test-only"}')
            env = os.environ.copy()
            env.update(
                LAB_NAME="day16-test",
                AWS_REGION="ap-southeast-2",
                TEST_AWS_SCRIPT=(ROOT / "aws/lab.sh").as_posix(),
                TEST_AWS_INPUT=fixture.as_posix(),
            )
            result = subprocess.run(
                [BASH, "-lc", r'''
aws() {
    python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@"
}
source "$TEST_AWS_SCRIPT" logs
fixture=$TEST_AWS_INPUT
if command -v cygpath >/dev/null 2>&1; then
    fixture=$(cygpath -u "$fixture")
fi
aw cloudformation create-stack --template-body "file://$fixture"
aw cloudformation deploy --template-file "$fixture"
aw ssm put-parameter --cli-input-json "file://$fixture"
aw secretsmanager create-secret --secret-string "file://$fixture"
aw ssm delete-parameters --names /day16/day16-test/llm-api-key/openrouter
'''],
                cwd=ROOT, env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = [json.loads(line) for line in result.stdout.splitlines()]
            for call, flag in zip(calls[1:5], ("--template-body", "--template-file", "--cli-input-json", "--secret-string")):
                with self.subTest(flag=flag):
                    value = call[call.index(flag) + 1].removeprefix("file://")
                    self.assertEqual(Path(value).read_text(), fixture.read_text())
            self.assertEqual(calls[0][4], "/ecs/day16-test")
            self.assertEqual(calls[5][-1], "/day16/day16-test/llm-api-key/openrouter")


if __name__ == "__main__":
    unittest.main()
