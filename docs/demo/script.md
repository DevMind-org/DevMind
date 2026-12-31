# DevMind · narrated walkthrough

Real browser captures. Loading and inference waits are cut. Frames are held for narration. Speech is synthesized locally with Windows Zira.

## 00:00 · One laptop, ten adapters

DevMind takes a repository from code review through testing to a supervised deployment preview. We wanted to know what an eight gigabyte laptop GPU could handle. These ten verified adapters share one four bit Qwen backbone.

## 00:16 · Lower loss, same accuracy

We inspected the team's Unsloth training records and verified the released weights. Then we trained a smaller adapter on sixteen original questions. Loss fell over three epochs, yet accuracy stayed at half. The tuned model called every example defective.

## 00:34 · Would the tests catch a bug?

The team's test adapter fared better. We generated tests for two functions with two random seeds. Two tuned outputs caught an intentional defect and passed on the reference. The base model managed none. We verified that the adapter layers actually ran.

## 00:53 · A reproducible defect

The React dashboard accepts a public GitHub repository or this included example. We separately checked GitHub ingestion on a real Python project. For a repeatable repair, we'll use a shipping service that charges customers at the exact free shipping threshold.

## 01:11 · Follow the run

Here we choose the full workflow and the fine tuned test model. Each step records its inputs. You can also run one agent, reuse a previous result on the same revision, or cancel. We've shortened the waits for local inference.

## 01:28 · Trace each finding

First, DevMind reads the selected code and repository context through restricted tools. It measures branching and flags missing documentation. We retain those findings independently of any generated summary. A separate SonarQube scan missed this business rule defect.

## 01:48 · Check the reviewer

The reviewer receives the code and earlier analysis. Its suggestions can be useful, but one run claimed a documented function lacked a docstring. We keep the original evidence and flag truncated answers so the reviewer can check them.

## 02:04 · Run the tests offline

An existing test covers only a small order. We generate independent unit, integration, web API and regression cases from the contract, alongside the model tests. Docker runs them without network access or host credentials. Now the boundary assertion fails.

## 02:24 · Protect the contract

One model suggestion was to change the expected fee to five. That would hide the defect. Instead, the fixture repair adjusts the comparison in a disposable copy. We rerun the tests and keep the original release gate blocked.

## 02:41 · A failing gate matters

The DevOps adapter labels possible failure causes. On GitHub, the trusted workflow reviews changed Python files, runs tests, and writes documentation and deployment guidance. We verified passing, failing and unavailable outcomes. The model cannot publish a change.

## 03:01 · Approve only a preview

Approval here authorizes exactly one offline compile check. A passing preview leaves the original test gate unchanged. We also tested rejection, cross account access, malicious instructions, dummy credential redaction and timeout recovery. The audit retains decisions without storing secrets.

## 03:24 · Eleven tests pass

These panels show which tests passed at each step. The repair is isolated. We can export this report as Markdown and reopen the same run. We checked that the saved data survived a server restart.

## 03:39 · Account for each call

This trace identifies each route, its weights, token counts and elapsed time. We compared the stored steps with the API and the downloaded report. Earlier failures remain in the run history and never count as successful model calls.

## 03:55 · Monitor the workload

The monitoring page summarizes actual calls across the account. We can inspect which agents consumed the most tokens or time. Experimental results use a separate fixed benchmark, so a dashboard run cannot silently change the research conclusions.

## 04:13 · Do extra steps help?

We measured prompting, context, caching, attention and batching on matched problems. Removing irrelevant text saved tokens. Adding a second reviewer increased latency and hurt quality. Batching raised total throughput, but each batch took longer.

## 04:32 · Small models need checks

Across six software engineering tasks, the small models did useful work. Four bit inference saved memory but lost accuracy. The larger general model ran faster on a different backend. Our conclusion is to use small models for bounded tasks with executable checks and human oversight.
