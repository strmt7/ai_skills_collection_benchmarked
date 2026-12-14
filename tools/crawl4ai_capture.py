"""Capture one native Crawl4AI result using the admitted public-page browser policy.

This product includes software developed by UncleCode (https://x.com/unclecode)
as part of the Crawl4AI project (https://github.com/unclecode/crawl4ai).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
AGENT = "AI-Skills-Research/0.9.6 (+https://github.com/strmt7/ai_skills_collection_benchmarked)"


def admit_sources() -> dict[str, Any]:
    """Verify the installed crawler source against its admitted build.

    Returns
    -------
    dict
        The source pin and verified runtime file declarations.

    Raises
    ------
    ValueError
        If the provider version differs or a source lies outside its isolated runtime.
    OSError
        If an admitted file cannot be read.
    """
    pin = json.loads((ROOT / "toolchains/crawl4ai/source.json").read_bytes())
    distribution = importlib.metadata.distribution("crawl4ai")
    if distribution.version != pin["version"]:
        raise ValueError("Installed provider version differs from the admitted source build")
    for record in pin["runtime_files"]:
        path = Path(str(distribution.locate_file(record["path"])))
        if not path.resolve().is_relative_to(Path(sys.prefix).resolve()):
            raise ValueError("Provider source lies outside the isolated interpreter")
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("Installed provider source differs: " + record["path"])
    return pin


def _document_url(value: object) -> tuple[str, int, str, str, str] | None:
    """Identify an HTTPS document independently of default authority spelling.

    Parameters
    ----------
    value : object
        Requested or observed URL value.

    Returns
    -------
    tuple or None
        Host, port, path, query and fragment, or None for an invalid identity.
    """
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.password is not None:
        return None
    return parts.hostname, 443 if port is None else port, parts.path or "/", parts.query, parts.fragment


def validate_url(url: str) -> None:
    """Require an explicit HTTPS URL for research.

    Parameters
    ----------
    url : str
        Requested source document URL.

    Raises
    ------
    ValueError
        If the URL has an invalid HTTPS identity or embedded credentials.
    """
    if _document_url(url) is None:
        raise ValueError("Research requires an explicit HTTPS URL without embedded credentials")


def native_url_matches(result: dict[str, Any], requested: object) -> bool:
    """Check the requested document and any observed provider redirect.

    Parameters
    ----------
    result : dict
        Native Crawl4AI result reporting the original and optional final URL.
    requested : object
        Exact URL declared for the capture.

    Returns
    -------
    bool
        Whether the original and final identities describe the requested page.
    """
    location = _document_url(requested)
    return (
        location is not None
        and result.get("url") == requested
        and (result.get("redirected_url") is None or _document_url(result["redirected_url"]) == location)
    )


def browser_url_matches(observations: object, requested: object) -> bool:
    """Check that the observed browser pages retain the requested document.

    Parameters
    ----------
    observations : object
        Browser evidence records from the capture.
    requested : object
        Exact URL declared for the capture.

    Returns
    -------
    bool
        Whether the verified browser observations all agree on the document.
    """
    location = _document_url(requested)
    return (
        location is not None
        and isinstance(observations, list)
        and bool(observations)
        and all(
            isinstance(page, dict)
            and page.get("navigator_webdriver") is True
            and _document_url(page.get("final_page_url")) == location
            for page in observations
        )
    )


def browser_commands() -> list[list[str]]:
    """List Chromium command arguments in the owned capture process tree.

    Returns
    -------
    list of list of str
        Command argument lists for currently visible browser children.
    """
    import psutil

    commands = []
    for child in psutil.Process().children(recursive=True):
        try:
            if any(name in child.name().lower() for name in ["chrome", "headless_shell"]):
                commands.append(child.cmdline())
        except psutil.NoSuchProcess:
            continue
    return commands


def browser_evidence(home: Path) -> dict[str, Any]:
    """Check the live browser arguments and its temporary profile location.

    Parameters
    ----------
    home : Path
        Owned crawler home that contains each observed browser profile.

    Returns
    -------
    dict
        Browser count, profile path digests and the verified flag list.

    Raises
    ------
    ValueError
        If a browser or isolated profile is missing, foreign or uses forbidden flags.
    """
    commands = browser_commands()
    profiles = []
    for arguments in commands:
        if any("AutomationControlled" in value for value in arguments) or any(
            value in {"--no-sandbox", "--disable-setuid-sandbox"} for value in arguments
        ):
            raise ValueError("The live browser has a forbidden automation or sandbox flag")
        for value in arguments:
            if value.startswith("--user-data-dir="):
                profile = Path(value.split("=", 1)[1]).resolve()
                if not profile.is_relative_to(home.resolve()):
                    raise ValueError("The live browser profile is outside the owned provider home")
                profiles.append(hashlib.sha256(str(profile).encode()).hexdigest())
    if not commands or not profiles:
        raise ValueError("Actual browser process and isolated profile evidence are missing")
    return {"browser_processes": len(commands), "profile_sha256": sorted(set(profiles)), "forbidden_flags": []}


async def capture(url: str, home: Path, *, check_robots: bool = False) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Capture native page JSON and the browser observations from that request.

    Parameters
    ----------
    url : str
        Explicit public HTTPS document URL.
    home : Path
        Owned crawler home for checking the live browser profile.
    check_robots : bool
        Enforce the site's robots rules for this capture.

    Returns
    -------
    tuple
        Native result object and browser observations, including final page URLs.

    Raises
    ------
    ValueError
        If a live browser observation violates the strict capture policy.
    """
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

    browser = BrowserConfig(
        headless=True,
        use_managed_browser=False,
        use_persistent_context=False,
        user_data_dir=None,
        enable_stealth=False,
        ignore_https_errors=False,
        user_agent=AGENT,
        verbose=False,
        accept_downloads=False,
    )
    run = CrawlerRunConfig(
        check_robots_txt=check_robots,
        page_timeout=45000,
        cache_mode=CacheMode.BYPASS,
        verbose=False,
        max_retries=0,
        fallback_fetch_function=None,
        proxy_config=None,
        proxy_rotation_strategy=None,
        extraction_strategy=None,
        magic=False,
        simulate_user=False,
        override_navigator=False,
        user_agent=AGENT,
    )
    observations = []
    async with AsyncWebCrawler(config=browser) as crawler:

        async def observe(page: Any, **_kwargs: Any) -> Any:
            validate_url(page.url)
            webdriver = await page.evaluate("navigator.webdriver")
            if webdriver is not True:
                raise ValueError("The live browser is hiding automation")
            observations.append(
                {
                    "navigator_webdriver": True,
                    "final_page_url": page.url,
                    **browser_evidence(home),
                }
            )
            return page

        crawler.crawler_strategy.set_hook("after_goto", observe)
        result = await crawler.arun(url, config=run)
        return result.model_dump(mode="json"), observations


def build_parser() -> argparse.ArgumentParser:
    """Declare the exact URL, output files, and owned crawler home.

    Returns
    -------
    argparse.ArgumentParser
        Parser for one isolated public capture.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--check-robots", action="store_true", help="Enforce robots.txt for this capture")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Write one immutable native capture and its eligibility metadata.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, defaulting to the process argument list.

    Returns
    -------
    int
        Zero when the exact document qualifies for scope review, otherwise one.

    Raises
    ------
    ValueError
        If the requested URL, output paths or admitted runtime are invalid.
    OSError
        If a required input or output cannot be accessed.
    """
    args = build_parser().parse_args(argv)
    validate_url(args.url)
    if args.output.exists() or args.metadata.exists():
        raise ValueError("Preserve existing result and metadata files; select new destinations")
    if os.environ.get("CRAWL4AI_CHROMIUM_SANDBOX") != "true":
        raise ValueError("Chromium sandbox opt-in is mandatory")
    pin = admit_sources()
    native, observations = asyncio.run(capture(args.url, args.home, check_robots=args.check_robots))
    data = (json.dumps(native, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with args.output.open("xb") as stream:
        stream.write(data)
    markdown = native.get("markdown", {})
    extracted = markdown.get("raw_markdown") if isinstance(markdown, dict) else markdown
    text = extracted if isinstance(extracted, str) else ""
    eligible = (
        native.get("success") is True
        and native.get("status_code") == 200
        and native_url_matches(native, args.url)
        and len(text.strip()) >= 80
        and browser_url_matches(observations, args.url)
    )
    metadata = {
        "provider_version": pin["version"],
        "intended_url": args.url,
        "native_url": native.get("url"),
        "native_result_sha256": hashlib.sha256(data).hexdigest(),
        "native_result_bytes": len(data),
        "status_code": native.get("status_code"),
        "success": native.get("success"),
        "error": native.get("error_message"),
        "markdown_characters": len(text),
        "scope_reviewed": False,
        "eligible_for_scope_review": eligible,
        "source_files_admitted": len(pin["runtime_files"]),
        "capture_implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "browser_observations": observations,
        "strict_policy": {
            "robots": args.check_robots,
            "tls_verification": True,
            "sandbox": True,
            "stealth": False,
            "automation_disclosed": True,
            "personal_profile": False,
            "external_llm": False,
            "max_retries": 0,
            "fallback": False,
        },
        "agent_efficacy_claim": False,
    }
    with args.metadata.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(metadata, indent=2) + "\n")
    print(
        json.dumps(
            {
                "eligible_for_scope_review": eligible,
                "status_code": metadata["status_code"],
                "markdown_characters": len(text),
                "provider_version": pin["version"],
            }
        )
    )
    return int(not eligible)


if __name__ == "__main__":
    raise SystemExit(main())
