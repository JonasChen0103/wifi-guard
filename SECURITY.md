# Security Policy

## Reporting a vulnerability in WifiGuard

Please **do not open a public issue**. Use GitHub's private reporting instead:
**Security → Report a vulnerability** on this repository. You should get a reply within 7 days.

In scope: anything that lets a malicious router, web page or Wi-Fi network make WifiGuard
leak data, run code, send credentials to the wrong host, or trigger scans without the user's consent.

## Found an insecure router with this tool?

That is not a WifiGuard vulnerability. Report it to the **network's administrator**
(IT staff, the owner). The tutorial site and the local check page both generate a report
template you can send. Do not log in to or change a router you don't own.

## Design guarantees

- On networks not listed in `allowlist.txt`, WifiGuard only reads the admin page and never sends a password.
- Factory credentials are only ever sent to the gateway itself: redirects that carry credentials are not followed, and system proxies are bypassed.
- The local check page's server listens on `127.0.0.1` only and rejects foreign `Host` headers (DNS rebinding) and cross-site requests.
- Router-supplied text is only rendered with `textContent`, and reaches notifications as an environment variable or command-line argument, never spliced into a script.
