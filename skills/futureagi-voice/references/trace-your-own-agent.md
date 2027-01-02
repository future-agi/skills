---
name: futureagi-voice-trace-your-own-agent
description: Make a self-hosted voice agent (LiveKit, Pipecat or your own STT, LLM and TTS loop) appear as calls in Future AGI - one conversation root per call, transcript, duration, reply delay - and check it with the official voice checker.
---

# Trace your own voice agent

Tried in December 2026 with `traceAI-livekit` 0.2.1 and `livekit-agents` 1.9.7, `traceAI-pipecat` 0.1.3 and `pipecat-ai` 1.19.0, `fi-instrumentation-otel` 1.5.2. The next releases (`traceAI-livekit` 0.2.2, `traceAI-pipecat` 0.1.4, `fi-instrumentation-otel` 1.5.3) were compared by reading their code; what differs is noted below.

## Why the calls do not appear

The Voice tab, the voice filters and `voiceCalls` evaluation tasks read one thing: a span of kind `CONVERSATION` that has **no parent**. The framework packages do not write one.

- LiveKit alone: the root is `agent_session`, kind `UNKNOWN`.
- Pipecat alone: the root is `conversation`, kind `CHAIN`.

In both cases the trace arrives and looks healthy, and no call is listed. From `traceAI-livekit` 0.2.2 and `traceAI-pipecat` 0.1.4 on, that root can hold the transcript, but its kind is the same. So give each call its own root. (The docs page for LiveKit opens a root without duration, turns or transcript. The one for Pipecat does not mention the root.)

## The wrapper

It writes the same field names as an imported Vapi call, so the queries, filters and evaluators in this skill work on both. Save it as `call_trace.py`:

```python
import json, time
from contextlib import contextmanager
from opentelemetry.context import Context

@contextmanager
def voice_call(tracer, call_id, caller, provider):
    """One call = one trace. Append a dict per turn: role ("user" or "assistant"), text,
    speech_s, and when known reply_delay_s (assistant) and interrupted (assistant)."""
    turns, began, status = [], time.monotonic(), "completed"
    with tracer.start_as_current_span("voice.call", context=Context(), attributes={
        "gen_ai.span.kind": "CONVERSATION", "gen_ai.system": provider,
        "session.id": call_id, "user.id": caller,
    }) as span:
        try:
            yield span, turns
        except Exception:
            status = "error"
            raise
        finally:
            said = [{"role": t["role"], "content": t["text"]} for t in turns]
            out = {"call.duration": time.monotonic() - began, "call.total_turns": len(turns),
                   "call.status": status, "conversation.transcript": json.dumps(said),
                   "fi.conversation.transcript": json.dumps([
                       {"id": str(i), **m, "duration": turns[i]["speech_s"]} for i, m in enumerate(said)])}
            for i, m in enumerate(said):
                out[f"conversation.transcript.{i}.message.role"] = m["role"]
                out[f"conversation.transcript.{i}.message.content"] = m["content"]
            spoke = {r: sum(t["speech_s"] for t in turns if t["role"] == r) for r in ("user", "assistant")}
            if spoke["user"]:
                out["call.talk_ratio"] = spoke["assistant"] / spoke["user"]
            delays = [t["reply_delay_s"] for t in turns if t.get("reply_delay_s") is not None]
            if delays:
                out["avg_agent_latency_ms"] = 1000 * sum(delays) / len(delays)
            if any("interrupted" in t for t in turns):
                out["user_interruption_count"] = sum(bool(t.get("interrupted")) for t in turns)
            span.set_attributes(out)
```

`context=Context()` is not decoration. Without it the call becomes a child of whatever span is open (a job, a web request, an earlier session in the same process) and disappears from the Voice tab. Use a pseudonym for `caller`, not a phone number. The transcript is stored, so check the consent and retention rules first.

## LiveKit

`pip install traceAI-livekit`. Inside the job entrypoint, because a job runs in its own process:

```python
provider = register(project_name="front-desk", project_type=ProjectType.OBSERVE,
                    set_global_tracer_provider=True)      # from fi_instrumentation, fi_instrumentation.fi_types
if not enable_http_attribute_mapping():                    # from traceai_livekit
    raise RuntimeError("Future AGI exporter not found")

with voice_call(provider.get_tracer("voice"), ctx.job.id, "caller-81f", "livekit") as (call, turns):
    session = AgentSession(...)                            # the user's own session
    closed = asyncio.Event()

    @session.on("close")
    def on_close(ev):
        call.set_attribute("ended_reason", ev.reason.value)  # participant_disconnected = the caller left
        closed.set()

    @session.on("conversation_item_added")
    def on_item(ev):
        m = ev.item
        if getattr(m, "role", None) in ("user", "assistant") and m.text_content:
            t = m.metrics
            turns.append({"role": m.role, "text": m.text_content,
                          "speech_s": max(0.0, t.get("stopped_speaking_at", 0) - t.get("started_speaking_at", 0)),
                          "reply_delay_s": t.get("e2e_latency"), "interrupted": m.interrupted})

    await session.start(agent=agent, room=ctx.room)
    await closed.wait()                                    # keeps the call open until it ends
```

`enable_*` also flushes when the job ends. Do not pass `provider.force_flush` to `ctx.add_shutdown_callback`: LiveKit hands it the shutdown reason as its timeout and nothing is sent. `LIVEKIT_TELEMETRY_ALLOW_PII=false` removes the content from LiveKit's own spans, not from the wrapper.

## Pipecat

`pip install traceAI-pipecat "pipecat-ai[tracing]"`. Register as above, with `enable_http_attribute_mapping` from `traceai_pipecat`, before you build the worker. Pass `enable_tracing=True` to `PipelineWorker` (`PipelineTask` is the old name), then choose one:

- **Full columns**: run the worker inside `with voice_call(...) as (call, turns)`, append the turns yourself, and set `ended_reason` on `call`.
- **Smallest change**: `PipelineWorker(..., additional_span_attributes={"gen_ai.span.kind": "CONVERSATION", "session.id": call_id, "user.id": caller})`. The call is listed, but its duration and turn columns stay empty. It has a transcript only from `traceAI-pipecat` 0.1.4 on, with `pipecat-ai` 1.13 or later; `FI_HIDE_INPUTS` or `FI_HIDE_OUTPUTS` leaves it out.

Never both: two conversation spans in one trace are two calls.

## Timings of each turn

These sit on child spans. **They are in seconds**; the fields on the call are in milliseconds.

| Framework | Span | Field |
| --- | --- | --- |
| LiveKit | `agent_turn` | `lk.e2e_latency` (caller stops to agent speaks), `lk.end_of_turn_delay`, `lk.transcription_delay`, `lk.interrupted` |
| LiveKit | `llm_node`, `tts_node` | `lk.response.ttft`, `lk.response.ttfb` |
| LiveKit | `user_turn` | `lk.transcript_confidence`: sort by it, lowest first, to find misheard turns |
| Pipecat | `turn` | `turn.user_bot_latency_seconds`, `turn.duration_seconds`, `turn.was_interrupted` |
| Pipecat | STT, LLM and TTS spans | `metrics.ttfb` |

- **Pipecat marks a turn that is open when the call ends as interrupted.** Only some of these carry `turn.ended_by_conversation_end`, so leave out the last turn of every call (the highest `turn.number`) before you count interruptions.
- **Neither framework counts the agent cutting in.** Look for interrupted agent turns that lasted under a second: the caller was still speaking, and the end of the turn was called too early.
- True/false fields are not in `run_sql`. Filter them with `list_spans` (`filter_type: boolean`).

## Keep test calls out of production numbers

A Vapi or Retell call from a simulation gets a mark when it is imported. Your own trace of a simulated call gets none, so it counts as a real call. Best: run the tests against a second worker with its own `agent_name`, staging tools and its own `project_name`. If there is only one worker, set `fi.simulation.origin` to `simulation` on `call` for test calls. On LiveKit the simulated caller joins with an identity that starts with `fagi-simulator` (agent-learning-kit 0.3.9).

## Recordings

An evaluator can only hear a call that has a recording URL it can fetch. Set one of `conversation.recording.stereo`, `conversation.recording.mono.combined`, `conversation.recording.mono.customer` or `conversation.recording.mono.assistant` on the call span. `record_egress` in `traceai_livekit` stores facts about a LiveKit egress on a child span. It does not record, and evaluators do not find its URL.

## Verify

The docs ship a checker with twelve gates. The walkthrough page prints its SHA-256: compare it before you run the file.

```bash
curl -fsSL https://docs.futureagi.com/fi_verify_voice.py -o fi_verify_voice.py && shasum -a 256 fi_verify_voice.py
export FI_PROJECT_NAME=front-desk-test  # preflight writes a fake one-second call here, or into a new project "preflight"
python fi_verify_voice.py preflight
# in the agent, before or after enable_http_attribute_mapping() (see below): import fi_verify_voice; fi_verify_voice.attach(provider)
python fi_verify_voice.py check         # after one call; set FI_VOICE_NO_RECORDING=1 when you store no audio
```

- **LiveKit, and Pipecat up to `traceAI-pipecat` 0.1.3: attach it after the mapping.** The mapping replaces the exporter, so a checker attached before it reports `V0 no spans captured`, although the call was sent.
- **Pipecat from 0.1.4 on: attach it before the mapping.** The mapping now wraps the exporter and works on a copy, so a checker attached after it sees the unmapped spans, and `V11` fails.
- `V3` and `V4` fail when the root has a parent or a second conversation span exists. `V7` needs a turn in which the caller spoke.
- **On LiveKit `V11` fails even when all is well** (`traceAI-livekit` 0.2.1 and 0.2.2): the mapping works on a copy that the checker does not see. Open one LLM span in the project instead, and look for its model, input and output.
- Set `FI_ENDPOINT` to your collector on a self-hosted install. The capture in `.fi_verify/` holds transcripts: keep it out of git.

Then find the same call with `search_traces`.

Full walkthrough: https://docs.futureagi.com/docs/cookbook/quickstart/instrument-and-verify-voice
