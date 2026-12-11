import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

import publish_audio_github as api  # pyright: ignore[reportMissingImports]


SHA = "0123456789abcdef0123456789abcdef01234567"


class Response:
    def __init__(self, value: object) -> None:
        self.data = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self):
        return self.data


def http_error(status: int) -> HTTPError:
    return HTTPError("https://api.github.com", status, "error", {}, io.BytesIO())


class PublishAudioGitHubTests(unittest.TestCase):
    def setUp(self) -> None:
        self.github = api.GitHub("https://api.github.com", "token", "owner/repo", "61")
        self.sleep = patch.object(api.time, "sleep").start()
        self.addCleanup(patch.stopall)

    @patch.object(api, "urlopen")
    def test_head_retries_504_then_checks_exact_rest_sha(self, urlopen) -> None:
        urlopen.side_effect = [http_error(504), Response({"head": {"sha": SHA}})]
        self.github.check_head(SHA)
        self.assertEqual(urlopen.call_count, 2)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.github.com/repos/owner/repo/pulls/61")
        self.assertEqual(request.get_method(), "GET")
        self.sleep.assert_called_once_with(1)

    @patch.object(api, "urlopen")
    def test_head_changed_invalid_or_unavailable_fails_closed(self, urlopen) -> None:
        for response in (
            Response({"head": {"sha": "f" * 40}}),
            Response({"head": {"sha": None}}),
            Response({"head": {}}),
        ):
            urlopen.side_effect = [response]
            with self.assertRaises(api.GitHubError):
                self.github.check_head(SHA)
        urlopen.side_effect = [http_error(504) for _ in range(api.ATTEMPTS)]
        with self.assertRaisesRegex(api.GitHubError, "504"):
            self.github.check_head(SHA)
        self.assertEqual(urlopen.call_count, 3 + api.ATTEMPTS)
        with self.assertRaisesRegex(api.GitHubError, "Invalid approved"):
            self.github.check_head("abc")

    @patch.object(api, "urlopen")
    def test_nontransient_error_is_not_retried(self, urlopen) -> None:
        urlopen.side_effect = http_error(403)
        with self.assertRaisesRegex(api.GitHubError, "403"):
            self.github.check_head(SHA)
        urlopen.assert_called_once()
        self.sleep.assert_not_called()

    @patch.object(api, "urlopen")
    def test_network_failure_is_retried(self, urlopen) -> None:
        urlopen.side_effect = [URLError("unavailable"), Response({"head": {"sha": SHA}})]
        self.github.check_head(SHA)
        self.assertEqual(urlopen.call_count, 2)

    @patch.object(api, "urlopen")
    def test_approval_delete_retries_but_missing_label_fails_closed(self, urlopen) -> None:
        urlopen.side_effect = [http_error(504), http_error(404)]
        with self.assertRaisesRegex(api.GitHubError, "404"):
            self.github.consume_approval()
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(urlopen.call_args.args[0].get_method(), "DELETE")

    @patch.object(api, "urlopen")
    def test_comment_reconciles_ambiguous_post_before_retry(self, urlopen) -> None:
        marker = "<!-- report -->"
        urlopen.side_effect = [
            Response([]), http_error(504),
            Response([{"id": 5, "body": marker}]), Response({"id": 5}),
        ]
        self.github.upsert_comment(marker, "report body")
        requests = [call.args[0] for call in urlopen.call_args_list]
        self.assertEqual([request.get_method() for request in requests], ["GET", "POST", "GET", "PATCH"])
        self.assertEqual(json.loads(requests[-1].data), {"body": f"{marker}\n\nreport body"})

    @patch.object(api, "urlopen")
    def test_comment_retries_post_when_reconciliation_finds_nothing(self, urlopen) -> None:
        urlopen.side_effect = [Response([]), http_error(503), Response([]), Response({"id": 1})]
        self.github.upsert_comment("<!-- marker -->", "body")
        self.assertEqual([call.args[0].get_method() for call in urlopen.call_args_list],
                         ["GET", "POST", "GET", "POST"])

    @patch.object(api, "urlopen")
    def test_final_ambiguous_post_is_reconciled_without_an_extra_post(self, urlopen) -> None:
        marker = "<!-- marker -->"
        urlopen.side_effect = (
            [item for _ in range(api.ATTEMPTS) for item in (Response([]), http_error(504))]
            + [Response([{"id": 5, "body": marker}]), Response({"id": 5})]
        )
        self.github.upsert_comment(marker, "body")
        methods = [call.args[0].get_method() for call in urlopen.call_args_list]
        self.assertEqual(methods.count("POST"), api.ATTEMPTS)
        self.assertEqual(methods[-2:], ["GET", "PATCH"])

    @patch.object(api, "urlopen")
    def test_comment_lookup_paginates_and_patch_retries(self, urlopen) -> None:
        marker = "<!-- marker -->"
        urlopen.side_effect = [
            Response([{"id": i + 1, "body": "other"} for i in range(100)]),
            Response([{"id": 101, "body": marker}]),
            http_error(502), Response({"id": 101}),
        ]
        self.github.upsert_comment(marker, "body")
        requests = [call.args[0] for call in urlopen.call_args_list]
        self.assertTrue(requests[1].full_url.endswith("page=2"))
        self.assertEqual(requests[-1].get_method(), "PATCH")
        self.assertTrue(requests[-1].full_url.endswith("/issues/comments/101"))

    @patch.object(api, "urlopen")
    def test_comment_lookup_failure_never_creates_comment(self, urlopen) -> None:
        urlopen.side_effect = [http_error(504) for _ in range(api.ATTEMPTS)]
        with self.assertRaises(api.GitHubError):
            self.github.upsert_comment("<!-- marker -->", "body")
        self.assertTrue(all(call.args[0].get_method() == "GET" for call in urlopen.call_args_list))

    @patch.object(api, "urlopen")
    def test_bad_comments_response_fails_closed(self, urlopen) -> None:
        urlopen.return_value = Response([{"body": "<!-- marker -->", "id": None}])
        with self.assertRaisesRegex(api.GitHubError, "comment ID"):
            self.github.upsert_comment("<!-- marker -->", "body")
        urlopen.assert_called_once()

    def test_workflow_uses_trusted_helper_for_both_checks_and_reporting(self) -> None:
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/publish-audio.yml").read_text()
        self.assertEqual(workflow.count("publish_audio_github.py check-head \"$HEAD_SHA\""), 2)
        self.assertNotIn("gh pr view", workflow)
        self.assertNotIn("gh pr comment", workflow)
        self.assertLess(workflow.index("Check out trusted code from main", workflow.index("pull-request:")),
                        workflow.index("Consume approval"))
        self.assertLess(workflow.index("check-head \"$HEAD_SHA\""),
                        workflow.index("Generate, verify, and stage audio"))
        self.assertLess(workflow.rindex("check-head \"$HEAD_SHA\""), workflow.index("git add -A"))


if __name__ == "__main__":
    unittest.main()
