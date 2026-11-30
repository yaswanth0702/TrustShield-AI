"""Restore the disposable CI database into a separate, network-isolated Postgres."""
import os
import subprocess
import tempfile
import time
from pathlib import Path

from smoke import ROOT, account, base_url, request


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Run in the disposable GitHub-hosted release workflow.")
    credentials, tokens = account(base_url())
    request(base_url(), "/api/auth/logout", token=tokens["accessToken"], method="POST")
    source = output("docker", "compose", "ps", "-q", "db")
    image = output("docker", "inspect", "--format", "{{.Image}}", source)
    with tempfile.TemporaryDirectory() as private_dir:
        archive = Path(private_dir) / "fixture.dump"
        subprocess.run(["bash", "scripts/backup-postgres.sh", archive], cwd=ROOT, check=True)
        container = output("docker", "run", "-d", "--network", "none",
                           "--tmpfs", "/var/lib/postgresql/data",
                           "-e", "POSTGRES_HOST_AUTH_METHOD=trust", "-e", "POSTGRES_USER=trustshield", image)
        target = ["docker", "exec", "-i", container]
        try:
            for _ in range(60):
                # TCP becomes ready only after the image finishes its temporary initialization server.
                if subprocess.run(target + ["pg_isready", "-qh", "127.0.0.1", "-U", "trustshield"]).returncode == 0:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Temporary restore database did not become ready")
            with archive.open("rb") as stream:
                subprocess.run(target + ["pg_restore", "--exit-on-error", "-U", "trustshield", "-d", "trustshield"],
                               stdin=stream, check=True)
            query = "SELECT count(*) FROM app_v1.users WHERE email_normalized = :'email';"
            matched = subprocess.check_output(target + ["psql", "-XAt", "-v", "ON_ERROR_STOP=1",
                                               "-U", "trustshield", "-d", "trustshield",
                                               "-v", "email=" + credentials["email"]], input=query, text=True)
            if matched.strip() != "1":
                raise RuntimeError("The restored synthetic account could not be verified")
            with (ROOT / "scripts/test-database.sql").open("rb") as checks:
                subprocess.run(target + ["psql", "-Xq", "-v", "ON_ERROR_STOP=1", "-U", "trustshield",
                                         "-d", "trustshield"], stdin=checks, check=True)
            print("PASS: restored a synthetic account, migrations and database constraints in isolation.")
        finally:
            subprocess.run(["docker", "rm", "-fv", container], check=True)


if __name__ == "__main__":
    main()
