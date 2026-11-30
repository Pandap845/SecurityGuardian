"""URL semantic rules R5-R7 plus the range checks regular expressions cannot do."""
import re

from ..models import Finding, Layer, Risk
from .nodes import Url

BRANDS = ("bbva", "banorte", "santander", "banamex", "iteso", "sat", "imss")
STANDARD_PORTS = (80, 443)
# Second-level labels of country domains (bbva.com.mx -> main domain is bbva.com.mx).
SECOND_LEVEL = {"com", "org", "net", "gob", "edu", "gov", "co"}


def finding(rule: str, message: str, risk: Risk) -> Finding:
    return Finding(Layer.SEMANTIC, message, rule=rule, risk=risk)


def validate_ranges(url: Url) -> list[Finding]:
    """Numbers the grammar accepts but a real URL can't have (octet 0-255, port 0-65535).

    The URL is not well formed, so this is a syntax error, not a risk: the
    semantic rules are not evaluated afterwards.
    """
    findings = []
    host = url.host
    if host.kind == "ipv4":
        bad = [o for o in host.text.split(".") if int(o) > 255]
        if bad:
            findings.append(Finding(
                Layer.SYNTAX, f"invalid IPv4 {host.text}: octet {bad[0]} is out of range 0-255"))
    if url.port is not None and int(url.port) > 65535:
        findings.append(Finding(Layer.SYNTAX, f"invalid port {url.port}: out of range 0-65535"))
    return findings


def main_domain_size(labels: list[str]) -> int:
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return 3
    return min(2, len(labels))


def brands_in(text: str) -> set[str]:
    """Brands that appear as a whole word of text (words split at non-alphanumerics)."""
    return set(re.split(r"[^a-z0-9]+", text.lower())) & set(BRANDS)


def evaluate(url: Url) -> list[Finding]:
    findings = []
    host = url.host
    port = int(url.port) if url.port is not None else None

    # R5
    if url.user is not None:
        findings.append(finding(
            "R5", f"user with '@' before the host; the real site is {host.text}", Risk.HIGH))

    # R6: brand in the user or in a subdomain, but not in the main domain
    if host.kind == "domain":
        size = main_domain_size(host.labels)
        main = host.labels[-size:]
        sub = host.labels[:-size]
        in_main = brands_in(" ".join(main))
        outside = brands_in(" ".join(sub)) | brands_in(url.user or "")
        for brand in sorted(outside - in_main):
            findings.append(finding(
                "R6", f"the brand '{brand}' appears outside the main domain ({'.'.join(main)})",
                Risk.HIGH))
    elif url.user:
        for brand in sorted(brands_in(url.user)):
            findings.append(finding(
                "R6", f"the brand '{brand}' appears in the user, not in the host", Risk.HIGH))

    # R7: one medium risk per signal
    if host.kind == "ipv4":
        findings.append(finding("R7", "IPv4 address instead of a domain", Risk.MEDIUM))
    if any(label.startswith("xn--") for label in host.labels):
        findings.append(finding("R7", "punycode prefix xn-- in the host", Risk.MEDIUM))
    if url.scheme == "http":
        findings.append(finding("R7", "http scheme (no encryption)", Risk.MEDIUM))
    if port is not None and port not in STANDARD_PORTS:
        findings.append(finding("R7", f"unusual port {port}", Risk.MEDIUM))
    return findings
