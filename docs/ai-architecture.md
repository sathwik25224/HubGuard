# Optional local explanations

Hubgrard 0.2.0 separates permission decisions from explanation presentation.

```text
Bounded discovery → safe YAML tree → Day 1 findings + static context
                                      ↓
                            deterministic recommendation
                                      ↓
                              allowlisted evidence
                                      ↓
                        optional loopback Ollama request
                                      ↓
                     validated explanation IDs → trusted text
```

The scanner never connects to a network. Advice is offline by default. Explicit
`--explain local` or `HUBGRARD_AI_ENABLED=true` enables the optional client;
`--no-ai` overrides environment configuration. `.env.example` documents settings;
Hubgrard does not read `.env`, target configuration files or credentials.

The client only uses `http://127.0.0.1:11434`: `GET /api/tags` checks that the
configured model is present and `POST /api/chat` requests a non-streaming JSON
response. It never installs Ollama, pulls models, supplies tools, evaluates model
output or changes workflows. HTTP proxies from the environment are not used;
redirects, non-200 responses and compressed responses are rejected. A socket
shutdown timer bounds the request after connection; connection time counts against
the deadline. The default timeout is 30 seconds, configurable from 1–60 seconds.
JSON response bodies are capped at 16,384 bytes by default (1,024–65,536 allowed).
Requests are capped at 16,384 bytes. HTTP header parsing additionally uses Python's
bounded header parser. At most four job explanations are requested per analysis;
a provider or validation failure opens a circuit and subsequent jobs use fallback.
The initial availability check is one additional bounded request.

## Information boundary

A newly constructed request object contains only cataloged scope/level enums,
PG001–PG003 IDs, predefined operation categories, confidence/status enums and
booleans. It excludes filenames, repository identifiers, job IDs/display names,
action references, source locations, raw YAML, comments, commands, expression
text, environment values and credentials. Unknown values cannot be copied into the
request. This is exclusion by allowlist, rather than reliance on secret-pattern
matching. Local reports contain relative filenames, job IDs and bounded action or
reusable-workflow references; treat those reports as potentially private.

The system prompt and allowed explanation sentences are shipped with the package.
The model must return exactly:

```json
{"explanation_ids": ["runtime_unknown", "validate"]}
```

Only IDs offered for that particular job are accepted. Extra fields, duplicate
JSON keys, duplicate/unknown IDs, nonstandard numbers, malformed/deep JSON, tool
calls, unfinished responses and oversized output are rejected. Arbitrary prose,
including credentials or instructions, is never displayed. Hubgrard renders the
selected IDs using trusted fixed sentences and labels them **Local AI advisory**.
This deliberately limits language flexibility in Day 2. It is a real optional
Ollama integration, not a free-form chatbot.

Deterministic explanations, findings, recommendations, impact, confidence and patch
eligibility always remain in the report. The model cannot approve or suppress them.
Failures produce a fixed status and deterministic fallback, without echoing server
errors or invalid model content. AI failure does not change a successful analysis's
exit code. `ai status` exits 2 if the provider/model cannot be verified and does not
claim that generation has been tested.

## Local service trust

The loopback service is part of the operator's trust boundary. Hubgrard rejects
model names containing `cloud` and remote model metadata, but cannot attest that a
local server or renamed model is honest. Run a trusted local-only Ollama service
with `OLLAMA_NO_CLOUD=1`; do not put a forwarding proxy on this port. No repository
content is sent even to that local service. See the official
[Ollama local-only configuration](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)
and [chat API](https://docs.ollama.com/api/chat).

Tests mock the HTTP transport and model responses; they need no network or model.
Live model generation is separately reported, never implied by mocked tests.
