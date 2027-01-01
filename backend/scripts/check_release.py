"""Look at the API and the site after a release. It only reads, and needs no password.

    cd backend
    PYTHONPATH=. .venv/bin/python scripts/check_release.py https://API-ADDRESS https://SITE-ADDRESS

It checks that the API is ready and lists salons, and that the public pages and
both sign-in pages open. It ends with an error if anything failed.
"""

import argparse
import html
import sys
from collections.abc import Callable

import httpx

PAGES = ["/", "/search", "/admin/login", "/platform/login"]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Check the live API and site without changing anything.")
    parser.add_argument("api", help="address of the API")
    parser.add_argument("site", help="address of the site")
    args = parser.parse_args(argv)
    api, site = args.api.rstrip("/"), args.site.rstrip("/")
    failed = False

    with httpx.Client(timeout=30, follow_redirects=True) as web:

        def check(address: str, look: Callable[[httpx.Response], str]):
            """`look` describes a good answer and raises ValueError for a bad one."""
            nonlocal failed
            try:
                answer = web.get(address)
                if answer.status_code != 200:
                    raise ValueError(f"answered {answer.status_code}: {answer.text[:100]}")
                print(f"ok      {address}  {look(answer)}")
                return answer
            except (httpx.HTTPError, ValueError, LookupError, TypeError) as problem:
                failed = True
                print(f"FAILED  {address}  {problem or type(problem).__name__}")

        def ready(answer: httpx.Response) -> str:
            body = answer.json()
            if body["status"] != "ready":
                raise ValueError(body["status"])
            return f"commit {body['commit']}"

        check(f"{api}/health/ready", ready)
        listed = check(f"{api}/salons", lambda answer: f"{len(answer.json())} salons" if answer.json() else "no salons")
        for page in PAGES:
            check(f"{site}{page}", lambda answer: "")

        for salon in listed.json()[:1] if listed else []:

            def names_the_salon(answer: httpx.Response) -> str:
                if salon["name"] not in html.unescape(answer.text):
                    raise ValueError("the page does not show the salon's name")
                return ""

            check(f"{site}/salons/{salon['slug']}", names_the_salon)

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
