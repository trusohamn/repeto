"""GitHub REST operations for the trusted publish-audio workflow."""

import argparse
import json
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


ATTEMPTS = 4
TRANSIENT_STATUSES = {429, 500, 502, 503, 504}


class GitHubError(Exception):
    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


class GitHub:
    def __init__(self, api_url: str, token: str, repository: str, pr: str) -> None:
        if not token or not re.fullmatch(r"[^/]+/[^/]+", repository):
            raise GitHubError("A GitHub token and owner/repository are required.")
        if not re.fullmatch(r"[1-9][0-9]*", pr):
            raise GitHubError("Invalid pull request number.")
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.repo = "/".join(quote(part, safe="") for part in repository.split("/"))
        self.pr = pr

    def request_once(self, method: str, path: str, payload: dict | None = None) -> object:
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(
            self.api_url + path,
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                body = response.read()
        except HTTPError as error:
            raise GitHubError(
                f"GitHub {method} {path} returned HTTP {error.code}.",
                transient=error.code in TRANSIENT_STATUSES,
            ) from None
        except (URLError, TimeoutError, ConnectionError) as error:
            raise GitHubError(
                f"GitHub {method} {path} failed to connect: {error}",
                transient=True,
            ) from None
        if not body:
            return None
        try:
            return json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GitHubError(f"GitHub {method} {path} returned invalid JSON.") from None

    @staticmethod
    def pause(attempt: int, error: GitHubError) -> None:
        delay = 2 ** (attempt - 1)
        print(f"{error} Retrying in {delay}s (attempt {attempt + 1}/{ATTEMPTS}).", file=sys.stderr)
        time.sleep(delay)

    def request(self, method: str, path: str, payload: dict | None = None) -> object:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return self.request_once(method, path, payload)
            except GitHubError as error:
                if not error.transient or attempt == ATTEMPTS:
                    raise
                self.pause(attempt, error)
        raise AssertionError("unreachable")

    def check_head(self, approved_sha: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", approved_sha):
            raise GitHubError("Invalid approved PR SHA.")
        result = self.request("GET", f"/repos/{self.repo}/pulls/{self.pr}")
        try:
            current = result["head"]["sha"]
        except (TypeError, KeyError):
            raise GitHubError("GitHub returned an invalid PR head response.") from None
        if not isinstance(current, str) or not re.fullmatch(r"[0-9a-f]{40}", current):
            raise GitHubError("GitHub returned an invalid PR head SHA.")
        if current != approved_sha:
            raise GitHubError(f"PR head changed to {current}; re-add the label to approve it.")

    def consume_approval(self) -> None:
        self.request("DELETE", f"/repos/{self.repo}/issues/{self.pr}/labels/publish-audio")

    def find_comment(self, marker: str) -> int | None:
        path = f"/repos/{self.repo}/issues/{self.pr}/comments"
        found = None
        for page in range(1, 101):
            comments = self.request("GET", f"{path}?per_page=100&page={page}")
            if not isinstance(comments, list):
                raise GitHubError("GitHub returned an invalid comments response.")
            for comment in comments:
                if not isinstance(comment, dict) or not isinstance(comment.get("body"), str):
                    raise GitHubError("GitHub returned an invalid comment.")
                if marker in comment["body"]:
                    comment_id = comment.get("id")
                    if not isinstance(comment_id, int) or isinstance(comment_id, bool) or comment_id < 1:
                        raise GitHubError("GitHub returned an invalid comment ID.")
                    found = comment_id
            if len(comments) < 100:
                return found
        raise GitHubError("Comment pagination exceeded 100 pages.")

    def upsert_comment(self, marker: str, body: str) -> None:
        if not marker or "\n" in marker:
            raise GitHubError("A single-line comment marker is required.")
        payload = {"body": f"{marker}\n\n{body}"}
        path = f"/repos/{self.repo}/issues/{self.pr}/comments"
        for attempt in range(1, ATTEMPTS + 1):
            comment_id = self.find_comment(marker)
            if comment_id is not None:
                self.request("PATCH", f"/repos/{self.repo}/issues/comments/{comment_id}", payload)
                return
            try:
                self.request_once("POST", path, payload)
                return
            except GitHubError as error:
                if not error.transient:
                    raise
                if attempt == ATTEMPTS:
                    comment_id = self.find_comment(marker)
                    if comment_id is None:
                        raise
                    self.request("PATCH", f"/repos/{self.repo}/issues/comments/{comment_id}", payload)
                    return
                self.pause(attempt, error)


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    head = subparsers.add_parser("check-head")
    head.add_argument("sha")
    subparsers.add_parser("consume-approval")
    comment = subparsers.add_parser("comment")
    comment.add_argument("--marker", required=True)
    args = parser.parse_args()
    try:
        github = GitHub(
            os.environ.get("GITHUB_API_URL", "https://api.github.com"),
            os.environ.get("GH_TOKEN", ""),
            os.environ.get("GITHUB_REPOSITORY", ""),
            os.environ.get("PR", ""),
        )
        if args.command == "check-head":
            github.check_head(args.sha)
        elif args.command == "consume-approval":
            github.consume_approval()
        else:
            github.upsert_comment(args.marker, sys.stdin.read())
    except GitHubError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
