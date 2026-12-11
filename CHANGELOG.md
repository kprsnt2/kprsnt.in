# Changelog

Notable changes to kprsnt.in. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The site deploys
continuously from `main`, so changes are grouped by date rather than version.
Automated content updates (swarm memory, daily views, job data) are not listed.

## [Unreleased]

### Added
- bp@kprsnt.in is forwarded to the owner by the email worker (no AI reply),
  like security@kprsnt.in.
- MCP write tool `send_message_to_prashanth`: a visitor's AI assistant can send
  a hiring enquiry, freelance request or feedback, which reaches the owner by
  email with Reply-To set to the visitor. Input is validated, and the tool is
  limited to 3 messages an hour per caller and 40 a day per instance.
- Both MCP servers negotiate the spec version (2024-11-05 up to 2025-11-25),
  give every tool a title and read-only or write hints, and return structured
  tool output. Notifications get 202 Accepted, an unknown
  `MCP-Protocol-Version` header gets 400, and error codes follow the spec.
- Chat search that works without an embeddings file: keyword (BM25) search
  over the portfolio facts and blog posts, merged with embedding search when
  `chat_data/embeddings.json` exists. `/api/chat` and the site chat widget
  now give the model the facts that match the question, and a 25-question
  retrieval eval (`scripts/eval_rag.py`) guards the quality.
- Daily agent swarm checks: the GitHub Scout ignores the swarm's own commits,
  a blog draft that cites commits or projects not in the day's activity is
  retried once and then held back, caught mistakes are kept in
  `ecosystem_swarm/lessons.md` for later runs, configured model names are
  checked against each provider's model list, and the swarm's scores come
  from what each run measured.
- Content license: posts, resume and case-study text, data and images are
  CC BY 4.0 (`LICENSE-CONTENT`); code stays MIT. Shown in the site footer.
- security@kprsnt.in as the private contact for security and Code of Conduct
  reports.
- Standard open-source project files: contributing guide, Code of Conduct,
  security policy, issue and pull request templates, CODEOWNERS, Dependabot
  and EditorConfig.
- `/favicon.ico` and a 192px PWA icon.
- CI job that builds and boots the Docker image.
- Health check after each Cloud Run deploy; deploys now run the tests first.
- CI runs the email worker's tests; nothing ran them before.
- Origin check: with `ORIGIN_VERIFY_SECRET` set, only requests carrying the
  matching `X-Origin-Verify` header (added by a Cloudflare Transform Rule) may
  set the client IP (`CF-Connecting-IP`) or skip the `*.run.app` redirect.
  Through the Cloud Run domain mapping, anyone could reach the app without
  Cloudflare and send those headers, so the AI endpoints' rate limits could
  be skipped. `/health` reports the check as `origin_check`.

### Removed
- The AI email auto-reply: the inbound-email webhook, the bots' "send resume"
  email tool, reply emails and owner notifications, along with the Resend
  dependency and the `RESEND_API_KEY`, `OWNER_NOTIFY_EMAIL`,
  `INTERVIEW_FROM_EMAIL` and `EMAIL_WEBHOOK_SECRET` settings. Mail to
  interview@, chat@ and security@kprsnt.in now goes to a person through
  Cloudflare Email Routing.

### Changed
- `/api/interview` and `/api/chat_agent` return only the answer
  (`email_sent` and `from` are gone; `from_email` / `send_email` are ignored).
  The bots point people to interview@kprsnt.in and the resume page.
- Static assets get a content-hash URL and a one-year cache. Previously they
  were served `no-cache`.
- `www.kprsnt.in` and direct `*.run.app` requests redirect to `https://kprsnt.in`.
- The OpenAI SDK loads on first use, which cuts cold-start import time from
  ~0.7s to ~0.2s.
- CI uses Python 3.12 to match the Docker image.

### Fixed
- The 512px PWA icon had its mark in the corner instead of centered.
- Chat bots passed the client's `history` to the model as sent: a `system`
  turn, image parts and any amount of text got through. History is now cut to
  user/assistant text, at most 8 turns and 12,000 characters. The chat
  endpoints refuse bodies over 128 KB, and every route has a 1 MB ceiling.
- The chat widget sent each question twice (in `history` and as the message),
  inserted answers as HTML, and showed "Connection error" when rate-limited.
  It now sends each question once, shows answers as text and shows the
  server's message, such as how long to wait.
- The /docs API playground inserted answers as HTML.
- Email worker: in a long reply (about 3,650+ characters) that quoted earlier
  mail, the bot lost the end of the new question. The whole quoted thread was
  sent and the API cut the message at 4,000 characters.
- `/jobs/dashboard` escapes scraped job titles and company names in its summary.
- `/api/jobs/data` and `/vault/<token>` returned 500 for a non-ASCII token
  instead of 404.
