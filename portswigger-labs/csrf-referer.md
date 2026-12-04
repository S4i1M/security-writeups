# CSRF bypassing Referer validation — the "absent header" fallback

A write-up of the PortSwigger lab *"CSRF where Referer validation depends on
header being present"* (Practitioner).

**Result:** solved. The email-change endpoint was vulnerable to CSRF because it
validated the `Referer` header **only when one was present**, and accepted the
request when it was missing. The exploit suppresses the header entirely with a
referrer policy.

---

## The lab

The application's "change email" form is protected by a `Referer` check instead
of a CSRF token. The goal is to host a page that makes a logged-in victim's
browser change their email address without their knowledge.

Credentials for the test account: `wiener:peter`.

## The vulnerable logic

A `Referer` check done properly looks like this:

```python
referer = request.headers.get("Referer")
if referer is None or not referer.startswith("https://target.net"):
    reject()
```

What this application actually does is closer to:

```python
referer = request.headers.get("Referer")
if referer is not None and not referer.startswith("https://target.net"):
    reject()
# if Referer is absent, fall through and process the request
```

That `if referer is not None` is the whole vulnerability. **The header is
optional**, and "optional" is read as "trustworthy". So the bypass is not to
forge a same-origin `Referer` — it is to make sure **no `Referer` is sent at
all**.

## Step 1 — confirm the fallback

The important diagnostic is not the exploit, it is proving the server tolerates
a missing header:

1. Log in as `wiener`, submit the email-change form, capture the `POST
   /my-account/change-email` request in Burp.
2. Send it to **Repeater**.
3. **Delete the `Referer` header entirely** and send it again.

If the response still processes the change, the fallback is confirmed: the
server does not require the header, it only checks it when present. That single
test tells you the entire attack before you write a line of HTML.

## Step 2 — the exploit

To make the victim's browser omit `Referer`, the page declares a referrer
policy. `<meta name="referrer" content="no-referrer">` applies the
`no-referrer` policy to every request originating from that document.

```html
<html>
  <head>
    <meta name="referrer" content="no-referrer">
  </head>
  <body>
    <form id="csrf-form"
          action="https://TARGET.net/my-account/change-email"
          method="POST">
      <input type="hidden" name="email" value="attacker@example.com" />
    </form>
    <script>
      document.getElementById("csrf-form").submit();
    </script>
  </body>
</html>
```

Host this on the exploit server and deliver it to the victim. The sequence is:

1. The victim's browser loads the attacker page.
2. The `no-referrer` policy is applied to the document.
3. The script auto-submits the form to the target.
4. The request arrives **with no `Referer` header**.
5. The server's `if referer is not None` branch is skipped, and the email is
   changed.

The `meta` tag belongs in `<head>` and **before** anything that could trigger a
request. A referrer policy set late in the document may not apply to requests
already in flight; putting it first is what makes the exploit reliable rather
than lucky.

## Why the control fails

`Referer` is a *heuristic* anti-CSRF control, not a real one. It is absent in
many legitimate situations:

- the user's browser or an extension suppresses it,
- the page sets a `no-referrer` policy,
- a redirect or an HTTPS→HTTP transition drops it,
- some privacy modes strip it by default.

A correct implementation therefore has to decide what "absent" means. Choosing
"allow" — which this app did — turns every one of those legitimate cases into a
CSRF hole.

## The proper fix

1. **Reject a missing `Referer`** as well as a foreign one — `if referer is None
   or not referer.startswith(origin): reject()`. This closes *this* bug but
   still leaves you depending on a header the client controls.
2. **Better: stop relying on `Referer` at all.** Use a **CSRF token**:
   per-session, unpredictable, embedded in the form, validated server-side on
   every state-changing request.
3. **Set `SameSite=Lax` or `Strict`** on the session cookie, so cross-site POSTs
   don't carry credentials in the first place.

Tokens plus `SameSite` is the defence that doesn't depend on browser behaviour.

## What I ruled out

The application also loads a live-chat widget, which produces `/chat` traffic
including WebSocket frames in Burp. It is unrelated to this lab — the
vulnerability is entirely the `Referer` fallback. Worth noting because it is
easy to spend an hour on an interesting-looking endpoint that has nothing to do
with the bug.

## The generalisable lesson

**When a security check is written as "if the header is present, validate it",
the bypass is to remove the input, not to forge it.**

The same shape appears repeatedly:

- `Origin` checks that only apply when `Origin` is set,
- `X-Forwarded-For` trust that assumes the header is always present,
- optional signature or `X-CSRF-Token` headers that are skipped when absent.

Whenever you see a validation with an "if present" condition, the first test is
always: *what happens if I delete it?*

## Takeaways

- Read the check as code, not as a feature. "Validates `Referer`" is not the
  same as "requires `Referer`".
- Confirm the fallback in Repeater **before** building the exploit — one deleted
  header beats twenty guesses.
- Browser referrer policy is an attacker-controlled lever, which is exactly why
  server-side tokens are the correct control.
- The fix is not "check `Referer` harder" — it is "don't depend on `Referer`".
