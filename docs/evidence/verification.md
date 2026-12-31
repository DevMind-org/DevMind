# Verification record

Checks executed on 31 December 2026. The main evidence is the linked data and the public workflow logs. IDs here identify disposable fixture runs.

|Check|Observed result|
|---|---|
|Application revision|[228f7db](https://github.com/mohamediliasskaddar/DevMind/commit/228f7db061e2750baac5ae666f2098f4c32978b1) on submission/verified|
|Hosted backend and frontend|[CI passed](https://github.com/mohamediliasskaddar/DevMind/actions/runs/53005534442) including locked frontend installation, production build and replay diff|
|Hosted integration and review|[Review job](https://github.com/mohamediliasskaddar/DevMind/actions/runs/53005534601/job/164122153704) passed the GitHub MCP read, 207 tests and the targeted model review|
|Local Python 3.13.14|pip check and Ruff passed. 207 passed, zero failed, seven integrations deselected. [Model and orchestrator](../../slm_server/tests/) subset 46 passed. [Security and workflow](../../backend/tests/test_workspace.py) subset 25 passed including Docker.|
|Enabled live integrations|Six passed, zero failed, one skipped for absent GitHub token, owner and repository. The skipped test ran successfully on the hosted runner. The separate local [Sonar scan](sonar.json) used Community Build on loopback, a project-scoped scan token and a distinct read user.|
|Clean checkout|Cloned [0939849](https://github.com/mohamediliasskaddar/DevMind/commit/09398491da71b1e3de30f2fbb8b431c6cbca1742) from GitHub and created a new Windows venv. Python 3.14 was incompatible with asyncpg. Python 3.13 installed requirements.windows.lock. Health OK, registration 201, project 201, history 200. npm ci audited 221 packages with no findings. Strict typecheck, build and regenerated OpenAPI type content diff passed.|
|Containers|Compose config validated. Isolated API image imported the application. Frontend image passed nginx configuration check. Sandbox collection failure, skip, timeout and recovery assertions passed.|
|Study|Replay validated 190 condition/task/seed keys. A new regrade without the published grade cache rescored 92 unique task/output pairs and yielded equal parsed summary JSON. [Runner](../../evaluation/reproduce.py)|
|Real repository|[pypa/sampleproject](repository.json), five Python files on revision 621e4974ca25ce531773def586ba3ed8e736b3fc. Compare [offline](repository-offline.json). No GitHub repository writes.|
|Single-agent history|[Producer](analysis.json) and [consumer](review.json) have identical snapshots and revisions. The review carries the producer's ID. Each trace agreed with its stored report and Markdown.|
|Approval and persistence|[Run 5e1f6017](workflow.json) made six non-mock calls. [Export](export.md) matched the run ID, revision and each recorded input digest. The API driver compared typed step usage, summed token and latency counters against the trace and compared the entire stored report after stopping and restarting the API. All assertions passed.|
|Failure handling|[Rejected preview](rejection.json) ended cancelled. A duplicate decision was refused with HTTP 409. [History](lifecycle.json) includes direct cancellation. [First](initial.json) and [second](focused.json) live workflows preserve failed responses.|
|Browser|[Playwright markers](browser.json) cover sign-in, cancellation, registry, evaluation, workflow, approval, download, reload, details and monitoring. Zero captured page errors or console errors.|
|Demo|[MP4](../demo/DevMind.mp4) duration 293.388 s, 1920 × 1080 H.264 with mono AAC 44.1 kHz. FFmpeg full decode exited 0. Peak audio −2.2 dB, mean −20.4 dB. Chromium started playback, sought to the final two seconds and ended with no media error. The 16-scene contact sheet and approval frame were checked. Windows Zira reads the [transcript](../demo/script.md).|

The integration suite and clean installation were checked before the last import and structured-triage changes. The updated Docker subset, real end-to-end workflow, local and hosted unit suites and hosted frontend build cover the revised application. Local checks used a dedicated test account, Redis and SQLite, a WSL2 CUDA server using the freshly verified release and a single worker. No application tokens, user database, source archives or unedited browser captures are included.

The MP4 SHA-256 is `b7f97b330051003b77aff772869ea1f513232dbccef39c731cc4d885ca12e99d`. Run `python -m scripts.verify_submission` after checkout for evidence integrity checks.
