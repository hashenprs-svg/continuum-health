# Live Claude setup (founder, on the Mac)

CONTINUUM runs fully offline by default. Live Claude extraction and Live Claude assistance switch on only when two things are true in the server environment: an Anthropic API key is present and `CONTINUUM_ALLOW_LIVE_AI=1` is set. The key never goes into source code, Git, the browser, logs, screenshots, archives or a chat.

## 1. Store the key in the macOS Keychain (once)

Open Terminal and run exactly this. It prompts for the key, so the key never appears in shell history:

```
security add-generic-password -a "$USER" -s continuum-anthropic -w
```

Paste the key at the prompt (nothing is shown while you paste), press Return, then enter it again if asked. Do not paste the key anywhere else.

To check that the entry exists without showing the key:

```
security find-generic-password -a "$USER" -s continuum-anthropic >/dev/null && echo "Keychain entry present"
```

## 2. Check the key without spending (models list only)

```
export ANTHROPIC_API_KEY="$(security find-generic-password -a "$USER" -s continuum-anthropic -w)"
.venv/bin/python scripts/check_live_ai.py
```

This calls only the free models list endpoint. It reports how many models the key can see and which model CONTINUUM would choose: `CONTINUUM_MODEL` if you set it and it is listed, otherwise the first listed model whose id contains `haiku`, else `sonnet`. It never prints the key.

## 3. Run the bounded live evaluation (optional, spends a little)

```
CONTINUUM_ALLOW_LIVE_AI=1 .venv/bin/python scripts/live_eval.py
```

It prints the chosen model and the estimated maximum cost before sending anything, then makes at most 6 extraction requests (the demo summary and five adversarial fixtures, all synthetic) and 4 assistant requests. Every request passes the budget guard. The result is written to `data/live_eval_result.json`. Commit that file only if you want it in the evidence (`git add -f` is not needed; it is not ignored). Then run `python -m continuum.eval` so evidence.json picks it up.

## 4. Start the application with live mode

```
CONTINUUM_ALLOW_LIVE_AI=1 ./run.sh
```

When `ANTHROPIC_API_KEY` is unset, `run.sh` reads the key from the Keychain entry above (macOS only, silently skipped if the entry is absent) and says so without showing it. The top bar shows the actual mode: Live Claude extraction and Live Claude assistance when live, Recorded extraction or Deterministic extraction and Offline workflow assistance when offline, Provider unavailable when the switch is on but the provider, the model check or the budget refuses.

Optional settings:

- `CONTINUUM_MODEL`: a model id. It must appear in the models list for your key, otherwise live mode stays off and the status shows why.
- `CONTINUUM_AI_BUDGET_USD`: aggregate cap. Default 2.00. Values above 2.00 are reduced to 2.00 in this release.
- `CONTINUUM_AI_REQUEST_CAP`: aggregate request cap. Default 60.
- `CONTINUUM_ANTHROPIC_VERSION`: API version header. Default 2023-06-01.

## Budget and reliability

- Before every request CONTINUUM estimates the cost conservatively (characters divided by 3 for input, plus the full output allowance) and refuses if the estimate plus everything already spent would pass the cap.
- Every request is recorded in the `usage` table of the application database with tokens, cost, latency, status and purpose. The cap reads that table, so it holds across restarts and demo resets.
- Output is limited to 2000 tokens per extraction and 500 per assistant answer. Requests time out after 20 seconds, with at most one retry on a timeout or a server error and none on other errors.
- Prices come from `data/pricing.json` (source and retrieval date recorded there). A model with no price entry is budgeted at the highest listed rate and its cost is labelled estimated, pricing unverified.
- If anything fails, CONTINUUM continues offline. The workflow never waits for a model.

## Turn live mode off

Stop the server (Control C) and start it again without `CONTINUUM_ALLOW_LIVE_AI=1`:

```
./run.sh
```

## Remove the key

```
security delete-generic-password -a "$USER" -s continuum-anthropic
unset ANTHROPIC_API_KEY
```

If the key may have been exposed anywhere, revoke it in the Anthropic Console as well.
