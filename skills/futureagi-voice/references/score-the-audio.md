---
name: futureagi-voice-score-the-audio
description: Choose evaluators that judge the recording of a voice call (dead air, unclear audio, interruption recovery, speech-to-text accuracy, pronunciation, voicemail), map them for live and simulated calls, and avoid the ones that pass or fail for the wrong reason.
---

# Score the call, not only the transcript

Cheapest first: the call's own numbers (delay, interruptions, end reason), then code evaluators, then judges that listen.

## Which evaluator for which failure

| Failure | Evaluator | Inputs | Read it with care |
| --- | --- | --- | --- |
| Long silence | `dead_air_detection` (code) | `input_audio` | Fails above 20% silence in total or one gap over 3000 ms. The total includes the caller's own thinking time, so set both limits from calls you consider good |
| Agent guessed at unclear speech | `unclear_audio_handling` | `conversation` as audio, `agent_prompt` if you have it | A call with no unclear audio passes with "Not applicable". Count those apart |
| Lost the thread after being cut off | `customer_agent_interruption_handling` | `conversation` | It judges the recovery, not whether the agent talked over the caller, although its description says so. A call without interruptions gets the full score. For talking over people use `ai_interruption_count` |
| Misheard words | `ASR/STT_accuracy` | `audio`, `generated_transcript` | It also expects "um" and punctuation, so a clean transcript can score low. Read the reason |
| Misheard words, correct text known | `word_error_rate` (code) | `reference`, `hypothesis` | The score is 1 minus the error rate: higher is better. Capitals and punctuation count as errors unless you set `normalize: true` |
| Robotic or canned speech | `conversational_naturalness` | `conversation` as audio | It does not judge interruptions |
| Noisy or distorted line | `audio_quality`, `audio_signal_metrics` | `input_audio` | `audio_signal_metrics` needs one speaker: give it the agent's track |
| Did it reach a mailbox | `voice_mail_detection`, then `voicemail_handling` | `conversation` as audio. Handling also needs `agent_prompt` | Detection passes when it **was** voicemail. Read handling only for those calls. An imported call has no `agent_prompt` field, so handling is skipped there |
| Acted before the caller agreed | `action_confirmation_gating` | `conversation` as audio, `transcript` and `agent_prompt` if you have them | Without tool calls in the transcript it judges only what the agent said. A call without an action passes with "Not applicable". Count those apart |

Names and inputs change: check with `list_eval_templates` (`search`) and `get_eval_template`. All 17 voice and chat checks: https://docs.futureagi.com/docs/evaluation/builtin/voice-and-chat-agent-evals

Three silent errors in `dead_air_detection`:

- **Line noise hides silence.** A frame counts as silent only below `silence_threshold`, 0.01 of full level by default. With steady noise at 0.02, a six-second gap measured 0 ms; with the threshold at 0.03 it measured 5950 ms. Set the threshold just above the noise of your line, not higher: at 0.03 a quiet speaker also counted as silence. Check it on one known-good call.
- **A stereo recording counts at half its level**, because the two channels are averaged. Map `conversation.recording.mono.combined` for this check. In a test, speech at a level of 0.015 was measured correctly in mono and read as silence for the whole call in stereo. Set the limits for the kind of file that you score.
- **A recording it cannot open scores as a failure**, with the reason "Dead air analysis unavailable". Drop those calls before you count.

## Live calls

`create_eval_config` with the evaluator, the project and the mapping, then `create_eval_task` with `row_type: "voiceCalls"`:

```json
{"eval_template": "<id>", "project": "<project>", "name": "stt-accuracy",
 "mapping": {"audio": "recording_url", "generated_transcript": "transcript"}}
```

- `recording_url` finds a recording on Vapi, Retell and Bland calls, but not the same kind: normally the mono file on Vapi and the stereo file on Retell. To know what you score, map the exact field, for example `conversation.recording.mono.combined`, which all three have. `transcript` finds the transcript.
- **A task on `voiceCalls` also scores, and bills, simulated calls.** Leave them out with `filters`: `{"filters": [{"column_id": "fi.simulation.origin", "filter_config": {"col_type": "SPAN_ATTRIBUTE", "filter_type": "text", "filter_op": "is_null"}}]}`.
- `customer_recording_url` and `assistant_recording_url` exist on Vapi calls only. On other providers the call is skipped, not failed: compare completed with skipped in `get_eval_task`.
- Limits of a code evaluator go in `config`: `{"params": {"gap_threshold_ms": 4000, "silence_threshold": 0.03}}`.
- Start with `run_type: "historical"` on calls you have already heard: name them in `filters` as `{"trace_id": ["<id>", "<id>"]}`, with `sampling_rate: 100` and a `spans_limit`. A `spans_limit` alone picks other calls. For calls older than 30 days add `date_range`: without it they are left out. Go to `continuous` when the verdicts match what you heard, with a low `sampling_rate` and a `weekly_spend_limit_usd`.

## Simulated calls

`add_run_evaluation` takes the environment `id`, the run as `execution_id` and the evaluator's `name`, and grades the finished calls without calling again. On a voice run the platform fills `conversation` with the recording, so the judge listens. It fills `transcript` and `agent_prompt` too.

- It does not offer `dead_air_detection`, `ASR/STT_accuracy`, `TTS_accuracy`, `word_error_rate` or the two voicemail checks. A person adds these in the app: environment, **Evaluations > Add evaluations**, then maps `input_audio` or `audio` to `call.voice_recording` and `generated_transcript` to `call.transcript`. After that, `add_run_evaluation` grades with them too.
- Recordings must be kept. An environment built with artifact level `metadata-only` or `traces` has none.

## Transcription errors, measured properly

A live call has no correct text to compare with. Two ways to get one:

1. **Simulated calls.** The caller's lines in the run are the words the simulator spoke. What the agent heard is on the agent's side. Vapi and Retell: the provider's transcript of the same call, found with `search_traces` and `simulation_filter: "only"`. LiveKit: the `user_turn` spans in the project that your worker sends to (`get_run_call_traces` has them only for an agent connected as code). Compare the two, turn by turn.
2. **Live calls.** Have a person correct a sample (30 to 50 calls is a sensible start), then use `word_error_rate`.

Report the words that matter (names, numbers, dates, drugs, addresses) apart from the total. An error rate of 5% that sits in the order numbers is a broken agent.

**Mispronounced words** have the right text and the wrong sound. Ask a custom evaluator that receives the recording about the exact words, for example "is hydroxyzine said correctly?". The `futureagi-evals` skill covers custom evaluators and checking a judge against people.
