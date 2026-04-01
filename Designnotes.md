# Design notes

## The one decision I'd change with more time

**I'd add structured output / tool-calling instead of parsing raw JSON from the LLM.**

Right now `llm_client.py` asks the model to return a JSON object, then parses the string
with `json.loads()`. This works, but it's fragile — if the model adds a preamble sentence
or wraps the response in markdown fences, the parse fails and we fall back to `hitl_review`.
There's a strip-fences workaround in the code, but it's patching over the real issue.

LangChain supports structured output via `.with_structured_output(MatchResponse)` on the
`ChatGroq` instance. This uses Groq's native function-calling / JSON mode under the hood,
so the model is constrained to emit valid JSON that matches the schema — no post-processing
needed. It would replace the entire `json.loads` + `model_validate` block with one line:

```python
llm = get_llm().with_structured_output(MatchResponse)
result = await llm.ainvoke([system, user])   # result is already a MatchResponse
```

I didn't use this from the start because `with_structured_output` requires the response
schema to be passed at chain-build time, which makes the client slightly harder to test
with a simple `AsyncMock`. The current design — plain `ainvoke` + manual parse — is easier
to mock in tests. With more time I'd invert that trade: accept the slightly more involved
test setup in exchange for a more robust production code path.

**What I consciously left out:**

The catalog's `restricted` flag is loaded but never acted on. The right behaviour is:
if the LLM matches a restricted commodity, force `hitl_review` regardless of confidence.
The data is there; it just needs a two-line check after the match result comes back.
