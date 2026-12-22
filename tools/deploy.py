"""Publish the committed project to a Hugging Face Space (created on the first run).

    hf auth login                                        # once, paste a write token
    python tools/deploy.py <your-hf-username>/audit-ai-mind

Uploads exactly the files git tracks, so .env, data/ and .venv/ can never be sent.
Refuses to run with uncommitted changes, so the Space always runs a known commit.
"""
import subprocess
import sys

from huggingface_hub import HfApi


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def main():
    if len(sys.argv) != 2 or sys.argv[1].count("/") != 1:
        sys.exit("usage: python tools/deploy.py <your-hf-username>/<space-name>")
    space = sys.argv[1]

    if git("status", "--porcelain").strip():
        sys.exit("You have uncommitted changes. Commit them first, so the Space runs "
                 "exactly what git has.")
    files = [f for f in git("ls-files").splitlines() if f]
    if any(f == ".env" or f.startswith("data/") for f in files):
        sys.exit("Refusing: .env or data/ is tracked by git. Remove it from git first.")
    commit = git("rev-parse", "--short", "HEAD").strip()

    api = HfApi()
    api.create_repo(space, repo_type="space", space_sdk="docker", exist_ok=True)
    api.upload_folder(folder_path=".", repo_id=space, repo_type="space",
                      allow_patterns=files, commit_message=f"Deploy {commit}")
    print(f"Uploaded {len(files)} files from commit {commit}.")
    print(f"Build log and app: https://huggingface.co/spaces/{space}")


if __name__ == "__main__":
    main()
